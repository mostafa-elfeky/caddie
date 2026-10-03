(function () {
  'use strict';

  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);

  function normaliseSuggestion(suggestion) {
    return typeof suggestion === 'string'
      ? {value: suggestion, label: suggestion}
      : {value: String(suggestion.value), label: String(suggestion.label || suggestion.value)};
  }

  class QuestionAsker {
    constructor(options) {
      this.root = options.root;
      this.getQuestions = options.questions;
      this.answers = options.answers || {};
      this.label = options.label || (value => value);
      this.onComplete = options.onComplete || (() => {});
      this.onSkip = options.onSkip || null;
      this.onChange = options.onChange || (() => {});
      this.completeLabel = options.completeLabel || 'Continue';
      this.skipLabel = options.skipLabel || 'Continue to form';
      this.currentId = options.currentId || null;
      this.index = 0;
      this.root.addEventListener('click', event => this.click(event));
      this.root.addEventListener('input', event => this.input(event));
      this.render();
    }

    questions() {
      const questions = this.getQuestions(this.answers).filter(Boolean);
      const current = questions.findIndex(question => question.id === this.currentId);
      if (current >= 0) this.index = current;
      this.index = Math.max(0, Math.min(this.index, Math.max(0, questions.length - 1)));
      this.currentId = questions[this.index]?.id || null;
      return questions;
    }

    suggestions(question) {
      const values = (question.suggestions || []).map(normaliseSuggestion);
      if (question.allowUnknown !== false && !values.some(item => item.value === 'unknown')) {
        values.push({value: 'unknown', label: 'I don\u2019t know yet'});
      }
      return values;
    }

    saveText() {
      const field = this.root.querySelector('[data-asker-text]');
      if (!field || !this.currentId) return;
      const value = field.value.trim();
      if (value) this.answers[this.currentId] = value;
      else if (!this.suggestions(this.questions()[this.index] || {}).some(item =>
        item.value === this.answers[this.currentId])) delete this.answers[this.currentId];
    }

    input(event) {
      if (!event.target.matches('[data-asker-text]') || !this.currentId) return;
      const value = event.target.value.trim();
      if (value) this.answers[this.currentId] = value;
      else delete this.answers[this.currentId];
      this.onChange(this.answers, this.currentId);
    }

    click(event) {
      const choice = event.target.closest('[data-asker-choice]');
      if (choice) {
        this.answers[this.currentId] = choice.dataset.askerChoice;
        this.onChange(this.answers, this.currentId);
        this.render();
        return;
      }
      const action = event.target.closest('[data-asker-action]');
      if (!action) return;
      this.saveText();
      if (action.dataset.askerAction === 'back') {
        this.index -= 1;
        this.currentId = null;
        this.render();
      } else if (action.dataset.askerAction === 'next') {
        this.index += 1;
        this.currentId = null;
        this.render();
      } else if (action.dataset.askerAction === 'complete') {
        this.onComplete(this.answers);
      } else if (action.dataset.askerAction === 'skip' && this.onSkip) {
        this.onSkip(this.answers);
      }
    }

    render() {
      const questions = this.questions();
      if (!questions.length) {
        this.onComplete(this.answers);
        return;
      }
      const question = questions[this.index];
      const suggestions = this.suggestions(question);
      const known = suggestions.some(item => item.value === this.answers[question.id]);
      const text = known ? '' : (this.answers[question.id] || '');
      this.root.innerHTML = `<div class="question-asker" data-question-id="${escapeHtml(question.id)}">
        <p class="question-progress">Question ${this.index + 1} of ${questions.length}</p>
        <h2 class="question-prompt">${escapeHtml(question.question)}</h2>
        <div class="question-suggestions">${suggestions.map(item =>
          `<button type="button" data-asker-choice="${escapeHtml(item.value)}" aria-pressed="${this.answers[question.id] === item.value}">${escapeHtml(item.label)}</button>`
        ).join('')}</div>
        <label class="question-other"><span>${escapeHtml(question.otherLabel || 'Something else')}</span>
          <textarea data-asker-text rows="3" placeholder="${escapeHtml(question.placeholder || 'Write your answer')}">${escapeHtml(text)}</textarea></label>
        <div class="question-actions">${this.index ? '<button type="button" data-asker-action="back">Back</button>' : ''}
          ${this.onSkip ? `<button type="button" data-asker-action="skip">${escapeHtml(this.skipLabel)}</button>` : ''}
          <button class="primary" type="button" data-asker-action="${this.index === questions.length - 1 ? 'complete' : 'next'}">${escapeHtml(this.index === questions.length - 1 ? this.completeLabel : 'Next')}</button>
        </div></div>`;
    }
  }

  window.ConsoleQuestionAsker = QuestionAsker;
}());
