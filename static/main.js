const byId = (id) => document.getElementById(id);
let uploaded = '';

// Text from files and from the model is always added as text, never as HTML.
const element = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) { node.textContent = text; node.dir = 'auto'; }
  return node;
};
const show = (container, ...nodes) => container.replaceChildren(...nodes);

document.querySelectorAll('.nav-link').forEach((link) => link.addEventListener('click', (event) => {
  event.preventDefault();
  document.querySelectorAll('.nav-link').forEach((other) => other.classList.toggle('active', other === link));
  document.querySelectorAll('.section').forEach((section) =>
    section.classList.toggle('d-none', section.id !== link.id.replace('-nav', '-section')));
}));

const request = async (url, options) => {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
  return data;
};
const post = (url, body) =>
  request(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

const handle = (formId, resultId, statusId, waiting, run) => byId(formId).addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = event.target.querySelector('button[type=submit]');
  button.disabled = true;
  byId(resultId).classList.remove('d-none');
  show(byId(statusId), element('div', 'alert alert-info', waiting));
  try {
    await run(byId(statusId));
  } catch (error) {
    show(byId(statusId), element('div', 'alert alert-danger', error.message));
  } finally {
    button.disabled = false;
  }
});

handle('upload-form', 'upload-result', 'upload-status', 'Reading the file...', async (status) => {
  byId('content-preview').classList.add('d-none');
  byId('key-terms').classList.add('d-none');
  const form = new FormData();
  form.append('file', byId('file-upload').files[0] || '');
  const data = await request('/api/upload', { method: 'POST', body: form });
  uploaded = data.content;
  show(status, element('div', 'alert alert-success', 'File ready. You can now ask about it or make a quiz.'));
  const preview = element('div', '', uploaded.length > 1000 ? `${uploaded.slice(0, 1000)}...` : uploaded);
  show(byId('content-text'), preview);
  show(byId('terms-list'), ...data.key_terms.map((term) => element('span', 'badge bg-primary', term)));
  byId('content-preview').classList.remove('d-none');
  byId('key-terms').classList.remove('d-none');
});

const answerCard = (title, text) => {
  const card = element('div');
  const body = element('p', 'card-text', text);
  body.style.whiteSpace = 'pre-wrap';
  card.append(element('h5', 'card-title', title), body);
  return card;
};

handle('ask-form', 'ask-result', 'answer-container', 'Thinking... This may take a moment.', async (status) => {
  const question = byId('question').value;
  const data = await post('/api/ask-question', { question, context: byId('context').value || uploaded });
  show(status, answerCard(question, data.answer));
});

handle('explain-form', 'explain-result', 'explanation-container', 'Thinking... This may take a moment.', async (status) => {
  const concept = byId('concept').value;
  const context = byId('concept-context').value || uploaded;
  const data = await post('/api/explain-concept', { concept, context, level: byId('level').value });
  show(status, answerCard(concept, data.answer));
});

handle('questions-form', 'questions-result', 'questions-container', 'Writing questions... This may take a moment.', async (status) => {
  const data = await post('/api/generate-questions', {
    content: byId('question-content').value || uploaded,
    num_questions: byId('num-questions').value,
    difficulty: byId('difficulty').value,
  });
  show(status, ...data.questions.map((item, index) => {
    const card = element('fieldset', 'card question-card mb-3');
    const body = element('div', 'card-body');
    const result = element('p', 'mt-2 mb-0');
    result.setAttribute('role', 'status');
    body.append(element('legend', 'h5 card-title', `${index + 1}. ${item.question}`));
    item.options.forEach((option, position) => {
      const row = element('label', 'form-check d-block');
      const input = element('input', 'form-check-input');
      input.type = 'radio';
      input.name = `question-${index}`;
      input.addEventListener('change', () => {
        body.querySelectorAll('input').forEach((other) => { other.disabled = true; });
        const verdict = position === item.correct ? 'Correct.' : `Not quite. The answer is: ${item.options[item.correct]}.`;
        result.textContent = `${verdict} ${item.explanation}`;
        result.dir = 'auto';
      });
      row.append(input, element('span', 'form-check-label', option));
      body.append(row);
    });
    body.append(result);
    card.append(body);
    return card;
  }));
});
