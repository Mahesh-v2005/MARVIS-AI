const state = { view: 'overview' };
const $ = (selector) => document.querySelector(selector);

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'MARVIS request failed');
  return data;
}

function showAuth(status) {
  const gate = $('#auth-gate');
  if (status.authenticated) { gate.classList.add('hidden'); return; }
  gate.classList.remove('hidden');
  const registering = !status.ownerRegistered;
  $('#auth-eyebrow').textContent = registering ? 'OWNER SETUP' : 'OWNER AUTHENTICATION';
  $('#auth-title').textContent = registering ? 'Your private workspace.' : 'Welcome back, owner.';
  $('#auth-copy').textContent = registering ? 'Create the owner credential that controls devices, tools, memory, and data.' : 'Authenticate to access your projects, diagnostics, permissions, and private knowledge.';
  $('#auth-submit').firstChild.textContent = registering ? 'Create owner account ' : 'Unlock MARVIS ';
  $('#password').autocomplete = registering ? 'new-password' : 'current-password';
  $('#auth-form').dataset.mode = registering ? 'register' : 'login';
}

async function loadAuth() {
  const status = await api('/api/v1/auth/status');
  showAuth(status);
  if (status.authenticated) { await runDoctor(); await loadModels(); }
}

async function submitAuth(event) {
  event.preventDefault();
  const form = $('#auth-form'); const button = $('#auth-submit');
  button.disabled = true; $('#auth-error').textContent = '';
  try {
    await api(`/api/v1/auth/${form.dataset.mode}`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({password: $('#password').value}) });
    $('#password').value = '';
    await loadAuth();
  } catch (error) { $('#auth-error').textContent = error.message; }
  button.disabled = false;
}

function showDiagnostics(data) {
  $('#diagnostics').innerHTML = data.tools.map((tool) => `<div class="diagnostic"><span>${tool.name}</span><small class="${tool.available ? 'ok' : 'missing'}">${tool.available ? escapeHtml(tool.version) : 'not detected'}</small></div>`).join('');
}

function escapeHtml(value) { return String(value).replace(/[&<>"']/g, (character) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[character])); }

async function runDoctor() {
  $('#run-doctor').textContent = 'Checking...';
  try { showDiagnostics(await api('/api/v1/doctor')); } catch (error) { $('#diagnostics').textContent = error.message; }
  $('#run-doctor').textContent = 'Run again';
}

async function createPlan() {
  const request = $('#request').value.trim();
  if (!request) { $('#request').focus(); return; }
  const button = $('#create-plan'); button.disabled = true; button.firstChild.textContent = 'Thinking...';
  try {
    const plan = await api('/api/v1/plan', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({request}) });
    $('#plan-result').classList.remove('hidden');
    $('#plan-result').innerHTML = `<h4>MARVIS PROJECT PLAN</h4><div><strong>${escapeHtml(plan.backend)}</strong> · ${escapeHtml(plan.database)}</div><ul>${plan.modules.map((module) => `<li>${escapeHtml(module)}</li>`).join('')}</ul><button class="primary approve" data-operation="modify_project">Approve &amp; build <span>→</span></button>`;
    $('.approve').addEventListener('click', approveBuild);
  } catch (error) { $('#plan-result').classList.remove('hidden'); $('#plan-result').textContent = error.message; }
  button.disabled = false; button.firstChild.textContent = 'Create project plan ';
}

async function approveBuild() {
  const button = $('.approve'); button.disabled = true; button.firstChild.textContent = 'Approval recorded...';
  await api('/api/v1/permissions/approve', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({operation: 'modify_project'}) });
  const plan = { project: $('#request').value.trim(), backend: $('#plan-result strong').textContent, database: $('#plan-result').textContent.includes('PostgreSQL') ? 'PostgreSQL' : 'SQLite for local development', modules: [...$('#plan-result li')].map((item) => item.textContent) };
  const result = await api('/api/v1/projects/build', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({plan}) });
  button.firstChild.textContent = `Generated ${result.files.length} files`;
}

async function refreshFiles() {
  const data = await api('/api/v1/workspace');
  $('#file-list').textContent = data.files.length ? data.files.join('\n') : 'No authorized project files indexed yet.';
}

async function indexWorkspace() {
  const button = $('#index-workspace'); button.disabled = true; button.firstChild.textContent = 'Indexing...';
  try { const result = await api('/api/v1/workspace/index', {method: 'POST'}); $('#index-status').textContent = `Indexed ${result.files} files into ${result.chunks} code-aware chunks.`; await refreshFiles(); }
  catch (error) { $('#index-status').textContent = error.message; }
  button.disabled = false; button.firstChild.textContent = 'Index workspace ';
}

async function searchWorkspace() {
  const query = $('#workspace-search').value.trim(); if (!query) return;
  try { const data = await api(`/api/v1/search?q=${encodeURIComponent(query)}`); $('#file-list').textContent = data.results.length ? data.results.map((item) => `${item.path}:${item.start_line}-${item.end_line} [${item.kind}]\n${item.content}`).join('\n\n---\n\n') : 'No indexed context matched that search.'; }
  catch (error) { $('#index-status').textContent = error.message; }
}

async function loadModels() {
  try {
    const data = await api('/api/v1/models');
    $('#model-status').textContent = data.available ? `${data.models[0].name} · local` : 'No local model installed';
  } catch (error) { $('#model-status').textContent = 'Model status unavailable'; }
}

async function sendChat(event) {
  event.preventDefault();
  const input = $('#chat-input'); const prompt = input.value.trim();
  if (!prompt) return;
  const submit = $('#chat-submit'); submit.disabled = true; $('#chat-error').textContent = '';
  const messages = $('#chat-messages'); messages.insertAdjacentHTML('beforeend', `<div class="message user"><span class="message-label">YOU</span><p>${escapeHtml(prompt)}</p></div><div class="message assistant pending"><span class="message-label">MARVIS</span><p>Thinking locally...</p></div>`);
  input.value = ''; messages.scrollTop = messages.scrollHeight;
  try {
    const result = await api('/api/v1/chat', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: prompt, conversationId: state.conversationId, language: $('#language-mode').value})});
    state.conversationId = result.conversationId;
    const contextNote = result.context?.length ? `<small class="context-note">Context used: ${result.context.map((item) => escapeHtml(`${item.path}:${item.start_line}`)).join(', ')}</small>` : '';
    $('.pending').outerHTML = `<div class="message assistant"><span class="message-label">MARVIS · ${escapeHtml(result.model)}</span><p>${escapeHtml(result.content).replace(/\n/g, '<br>')}</p>${contextNote}</div>`;
  } catch (error) { $('.pending').remove(); $('#chat-error').textContent = error.message; }
  submit.disabled = false; messages.scrollTop = messages.scrollHeight;
}

document.querySelectorAll('.nav-item').forEach((button) => button.addEventListener('click', () => {
  document.querySelectorAll('.nav-item').forEach((item) => item.classList.remove('active'));
  document.querySelectorAll('.view').forEach((view) => view.classList.remove('active-view'));
  button.classList.add('active'); state.view = button.dataset.view; $(`#${state.view}`).classList.add('active-view'); $('#view-title').textContent = button.textContent.trim();
}));
$('#run-doctor').addEventListener('click', runDoctor);
$('#create-plan').addEventListener('click', createPlan);
$('#refresh-files').addEventListener('click', refreshFiles);
$('#index-workspace').addEventListener('click', indexWorkspace);
$('#search-workspace').addEventListener('click', searchWorkspace);
$('#chat-form').addEventListener('submit', sendChat);
$('#auth-form').addEventListener('submit', submitAuth);
$('#lock').addEventListener('click', async () => { await api('/api/v1/auth/logout', {method: 'POST'}); showAuth({ownerRegistered: true, authenticated: false}); });
loadAuth().catch((error) => { $('#auth-error').textContent = error.message; });
