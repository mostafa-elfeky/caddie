// Speech to text in the browser, off the page's thread.
//
// Transformers.js (Apache-2.0) and the Whisper weights (MIT, converted to ONNX
// by onnx-community) load from public CDNs on first use and stay in the
// browser's cache. Audio never leaves this worker: it arrives as 16 kHz mono
// samples and only the text goes back.
//
// Messages in:  {type:'plan', id, model:'base'|'small'|'turbo'}
//               {type:'load', model}
//               {type:'transcribe', id, model, language:''|'ar'|…, hint:'live words', audio:Float32Array}
// Messages out: {type:'plan', id, model, name, device, bytes, cached}
//               {type:'progress', file, loaded, total}
//               {type:'status', stage:'loading'|'ready'|'transcribing', device, model}
//               {type:'result', id, text, language, device, model, name}
//               {type:'error', id, stage:'load'|'run', message}
//
// Whisper always runs with task 'transcribe' (never 'translate'): Arabic stays
// Arabic and English stays English. The language is the one the person pinned
// in Settings, Voice, or Whisper's own guess (see detect() below).
//
// Mixed languages (checked with Whisper Turbo on Arabic and English
// recordings): Whisper writes one language per pass and leaves out phrases in
// the other, and its guess can pick English for mostly Arabic speech, which
// drops the Arabic. So when the live words (the hint) contain a script other
// than Latin, the guess is limited to languages written in it; and when they
// mix that script with Latin words, a recording of up to 30 seconds is
// decoded with the live words as Whisper's previous text (its prompt), which kept
// both languages in those tests. Transformers.js 4.2.0 declares prompt_ids
// but does not apply them, so the prompt tokens are passed here directly.

const LIBRARY = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.2.0/dist/transformers.min.js';
const CACHE = 'transformers-cache';   // where Transformers.js keeps what it downloads
const HUB = 'https://huggingface.co/';
// Exact model revisions, so a later push to any repository cannot change what
// runs here without a change to this file. Sizes are the ONNX files each
// device loads (the JSON and tokenizer files add about 3 MB).
const MODELS = {
  base: {id: 'onnx-community/whisper-base', revision: '1846881b6b3a3024392c1eea3ad983695bc23925', name: 'Whisper Base'},
  small: {id: 'onnx-community/whisper-small', revision: '36050c46d777d46dc4b5f43f6d90574fc38f8732', name: 'Whisper Small'},
  // large-v3-turbo: large-v3's encoder with a 4-layer decoder. GPU only: on
  // WASM it would take minutes, so without WebGPU Whisper Small runs instead.
  turbo: {id: 'onnx-community/whisper-large-v3-turbo', revision: '360ebcde2559d60bb474678be3c1de9ef347d01a', name: 'Whisper Turbo', gpu: true},
};
// Checked with Transformers.js 4.2.0 against these exact revisions:
// - base and small on a GPU keep an fp32 encoder: the fp16 encoder of base
//   turned a clear spoken sentence into the single word "I";
// - turbo on a GPU uses its fp16 encoder (1,274 MB; fp32 would be 2,548 MB),
//   as the Transformers.js WebGPU demo does, and it transcribes correctly;
// - the decoder is q4 everywhere: its q8, int8 and uint8 files fail to load
//   in WASM ("Missing required scale"), which would leave no fallback.
const DTYPES = {
  gpu: {encoder_model: 'fp32', decoder_model_merged: 'q4'},
  turbo: {encoder_model: 'fp16', decoder_model_merged: 'q4'},
  wasm: {encoder_model: 'q8', decoder_model_merged: 'q4'},
};
const FILES = {fp32: '', fp16: '_fp16', q8: '_quantized', q4: '_q4'};
// Bytes per model and device, from the Hugging Face file listing of each revision.
const BYTES = {
  base: {webgpu: 82468078 + 123602419, wasm: 23201314 + 123602419},
  small: {webgpu: 352825870 + 233149327, wasm: 92326160 + 233149327},
  turbo: {webgpu: 1274342603 + 334147222},
};
const RATE = 16000;

let library = null;
let gpu = null;            // Promise<boolean>: whether WebGPU has an adapter here
const loaded = {};
const broken = {};         // model -> true once it failed on the GPU in this worker

function post(message) { self.postMessage(message); }

async function lib() {
  if (!library) {
    library = import(LIBRARY).then(module => {
      module.env.allowLocalModels = false;
      module.env.useBrowserCache = true;
      return module;
    }, error => { library = null; throw error; });
  }
  return library;
}

function webgpu() {
  if (!gpu) {
    gpu = (async () => {
      try {
        if (!self.navigator || !navigator.gpu) return false;
        return !!(await navigator.gpu.requestAdapter());
      } catch (error) {
        return false;
      }
    })();
  }
  return gpu;
}

function dtypeFor(key, device) {
  if (device !== 'webgpu') return DTYPES.wasm;
  return key === 'turbo' ? DTYPES.turbo : DTYPES.gpu;
}

// The model that will actually run for a request, and where: turbo needs a
// GPU (and one that ran it), otherwise Whisper Small.
async function choose(name) {
  let key = MODELS[name] ? name : 'base';
  const hasGpu = await webgpu();
  if (MODELS[key].gpu && (!hasGpu || broken[key])) key = 'small';
  const device = hasGpu && !broken[key] ? 'webgpu' : 'wasm';
  return {key, device};
}

// Whether every ONNX file this model needs on this device is already in the
// browser's cache, so polishing can start without a download.
async function cached(key, device) {
  try {
    if (typeof caches === 'undefined') return false;
    const cache = await caches.open(CACHE);
    const spec = MODELS[key], dtype = dtypeFor(key, device);
    const names = Object.keys(dtype).map(part => part + FILES[dtype[part]] + '.onnx');
    for (const file of names) {
      if (!(await cache.match(HUB + spec.id + '/resolve/' + spec.revision + '/onnx/' + file))) return false;
    }
    return true;
  } catch (error) {
    return false;
  }
}

async function plan(name) {
  const {key, device} = await choose(name);
  return {model: key, name: MODELS[key].name, device, bytes: BYTES[key][device] || 0, cached: !!loaded[key + '@' + device] || await cached(key, device)};
}

async function build(module, key, device) {
  const spec = MODELS[key];
  return module.pipeline('automatic-speech-recognition', spec.id, {
    revision: spec.revision,
    device,
    dtype: dtypeFor(key, device),
    progress_callback: info => {
      if (info && info.status === 'progress') {
        post({type: 'progress', file: String(info.file || ''), loaded: info.loaded || 0, total: info.total || 0});
      }
    },
  });
}

async function load(name) {
  const {key, device} = await choose(name);
  const slot = key + '@' + device;
  if (!loaded[slot]) {
    loaded[slot] = (async () => {
      post({type: 'status', stage: 'loading', model: key});
      const module = await lib();
      if (device === 'webgpu') {
        try {
          return {asr: await build(module, key, 'webgpu'), device: 'webgpu', module, key};
        } catch (error) {
          broken[key] = true;
          // Turbo is not moved to WASM (too slow there); the caller keeps its text.
          if (MODELS[key].gpu) throw error;
          // A GPU that cannot run the model is not a reason to fail: WASM runs anywhere.
        }
      }
      return {asr: await build(module, key, 'wasm'), device: 'wasm', module, key};
    })().catch(error => { delete loaded[slot]; throw error; });
  }
  return loaded[slot];
}

// Transformers.js does not detect the spoken language for Whisper: without a
// language it assumes English, which turns Arabic speech into an English
// translation. One decoder step over the first 30 seconds reads Whisper's own
// language guess, as the reference implementation does.
async function detect(engine, audio, candidates) {
  try {
    const {asr, module} = engine;
    const config = asr.model.generation_config || {};
    const ids = config.lang_to_id;
    if (!ids || config.decoder_start_token_id == null) return '';
    const {input_features} = await asr.processor(audio.subarray(0, RATE * 30));
    const start = new module.Tensor('int64', BigInt64Array.from([BigInt(config.decoder_start_token_id)]), [1, 1]);
    const output = await asr.model({input_features, decoder_input_ids: start});
    const logits = output.logits;
    const width = logits.dims[logits.dims.length - 1];
    const data = logits.data;
    const offset = data.length - width;
    let best = '', score = -Infinity;
    for (const [token, id] of Object.entries(ids)) {
      if (candidates && candidates.indexOf(token.slice(2, -2)) < 0) continue;
      const value = Number(data[offset + id]);
      if (value > score) { score = value; best = token; }
    }
    return best.replace(/^<\|/, '').replace(/\|>$/, '');
  } catch (error) {
    return '';
  }
}

// Languages Whisper may guess when the live words are written in a script
// other than Latin. Latin script alone limits nothing.
const SCRIPTS = [
  [/[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/, ['ar', 'fa', 'ur', 'ps', 'sd', 'ug']],
  [/[\u0590-\u05FF]/, ['he', 'yi']],
  [/[\u0400-\u04FF]/, ['ru', 'uk', 'bg', 'sr', 'mk', 'be', 'kk', 'tg', 'mn', 'ba', 'tt']],
  [/[\u0370-\u03FF]/, ['el']],
  [/[\u0900-\u097F]/, ['hi', 'mr', 'ne', 'sa']],
  [/[\uAC00-\uD7AF\u1100-\u11FF]/, ['ko']],
  [/[\u3040-\u30FF]/, ['ja']],
  [/[\u4E00-\u9FFF]/, ['zh', 'yue', 'ja']],
  [/[\u0E00-\u0E7F]/, ['th']],
];
const LATIN = /[A-Za-z\u00C0-\u024F]/;

// What the live words say about the language: the candidates for Whisper's
// guess, and whether a non-Latin script is mixed with Latin words.
function scripts(hint) {
  const words = String(hint || '').split(/\s+/).filter(Boolean);
  let best = null, count = 0, latin = 0;
  for (const [pattern, langs] of SCRIPTS) {
    const n = words.filter(word => pattern.test(word)).length;
    if (n > count) { count = n; best = langs; }
  }
  for (const word of words) if (LATIN.test(word) && !SCRIPTS.some(([pattern]) => pattern.test(word))) latin += 1;
  return {candidates: best, mixed: !!best && latin > 0};
}

// A language pinned in Settings, Voice ("ar" from "ar-EG"), when this model knows it.
function pinned(engine, language) {
  const code = String(language || '').toLowerCase().split('-')[0];
  if (!/^[a-z]{2,3}$/.test(code)) return '';
  const ids = (engine.asr.model.generation_config || {}).lang_to_id || {};
  return ids['<|' + code + '|>'] != null ? code : '';
}

// One window of up to 30 seconds, decoded after the live words as Whisper's
// previous text: <|startofprev|> prompt <|startoftranscript|> <|lang|>
// <|transcribe|> <|notimestamps|>. Returns '' when it cannot be done.
async function prompted(engine, audio, spoken, hint) {
  const {asr} = engine;
  const tokenizer = asr.tokenizer, config = asr.model.generation_config || {};
  const previous = tokenizer.encode('<|startofprev|>', {add_special_tokens: false});
  const language = (config.lang_to_id || {})['<|' + spoken + '|>'];
  const task = (config.task_to_id || {}).transcribe;
  if (previous.length !== 1 || language == null || task == null || config.no_timestamps_token_id == null) return '';
  // Whisper allows a prompt of up to half its 448-token context; the most
  // recent words matter most.
  const prompt = tokenizer.encode(' ' + String(hint).trim(), {add_special_tokens: false}).slice(-120);
  const init = [previous[0], ...prompt, config.decoder_start_token_id, language, task, config.no_timestamps_token_id];
  const {input_features} = await asr.processor(audio);
  const output = await asr.model.generate({inputs: input_features, decoder_input_ids: init, max_new_tokens: 446 - init.length});
  const sequence = (output.tolist ? output.tolist() : output[0].tolist())[0].map(Number);
  return tokenizer.decode(sequence.slice(init.length), {skip_special_tokens: true}).trim();
}

self.addEventListener('message', async event => {
  const message = event.data || {};
  if (message.type === 'plan') {
    try {
      post(Object.assign({type: 'plan', id: message.id}, await plan(message.model)));
    } catch (error) {
      post({type: 'error', id: message.id, stage: 'load', message: String(error && error.message || error)});
    }
    return;
  }
  if (message.type === 'load') {
    try {
      const engine = await load(message.model);
      post({type: 'status', stage: 'ready', device: engine.device, model: engine.key});
    } catch (error) {
      post({type: 'error', id: null, stage: 'load', message: String(error && error.message || error)});
    }
    return;
  }
  if (message.type !== 'transcribe') return;
  let engine;
  try {
    engine = await load(message.model);
  } catch (error) {
    post({type: 'error', id: message.id, stage: 'load', message: String(error && error.message || error)});
    return;
  }
  try {
    post({type: 'status', stage: 'transcribing', device: engine.device, model: engine.key});
    const audio = message.audio instanceof Float32Array ? message.audio : new Float32Array(message.audio || []);
    const hint = scripts(message.hint);
    const spoken = pinned(engine, message.language) || await detect(engine, audio, hint.candidates);
    let text = '';
    if (hint.mixed && spoken && audio.length <= RATE * 30) {
      try { text = await prompted(engine, audio, spoken, message.hint); } catch (error) { text = ''; }
    }
    if (!text) {
      // Never 'translate': the words come back in the language they were said
      // in. Timestamps make Whisper read on through the whole recording,
      // which kept more of a second language in the tests above.
      const options = {task: 'transcribe', chunk_length_s: 30, stride_length_s: 5, return_timestamps: true};
      if (spoken) options.language = spoken;
      const output = await engine.asr(audio, options);
      text = (Array.isArray(output) ? output.map(item => item.text).join(' ') : output && output.text) || '';
    }
    post({type: 'result', id: message.id, text: text.trim(), language: spoken, device: engine.device,
      model: engine.key, name: MODELS[engine.key].name});
  } catch (error) {
    post({type: 'error', id: message.id, stage: 'run', message: String(error && error.message || error)});
  }
});
