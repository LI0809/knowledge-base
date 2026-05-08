let simplemde = null;
let currentNoteId = null;
let currentTagFilter = null;
let searchQuery = '';

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// --- Init ---
function init() {
  loadTags();
  loadNotes();

  $('#btn-new-note').addEventListener('click', createNewNote);
  $('#btn-save').addEventListener('click', saveCurrentNote);
  $('#btn-delete').addEventListener('click', deleteCurrentNote);
  $('#search-input').addEventListener('input', debounce(onSearch, 300));
  $('#new-tag-input').addEventListener('keydown', onAddTagKey);
  $('#note-tags-input').addEventListener('keydown', onNoteTagKey);
  $('#note-title').addEventListener('input', debounce(autoSave, 800));

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 's') {
      e.preventDefault();
      saveCurrentNote();
    }
  });
}

// --- API helpers ---
async function api(path, options = {}) {
  const res = await fetch('/api' + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

// --- Notes ---
async function loadNotes() {
  const params = new URLSearchParams();
  if (currentTagFilter) params.set('tag', currentTagFilter);
  if (searchQuery) params.set('search', searchQuery);

  const notes = await api('/notes?' + params.toString());
  renderNoteList(notes);
}

function renderNoteList(notes) {
  const list = $('#note-list');
  const count = $('#note-count');
  const title = $('#list-title');

  if (searchQuery) {
    title.textContent = `Search: "${searchQuery}"`;
  } else if (currentTagFilter) {
    title.textContent = `#${currentTagFilter}`;
  } else {
    title.textContent = 'All Notes';
  }
  count.textContent = `${notes.length} note${notes.length !== 1 ? 's' : ''}`;

  if (notes.length === 0) {
    list.innerHTML = '<div class="empty-state">No notes found</div>';
    return;
  }

  list.innerHTML = notes.map(n => {
    const date = new Date(n.updated_at).toLocaleDateString('zh-CN');
    const tagsHtml = (n.tags || []).map(t =>
      `<span>#${escapeHtml(t.name)}</span>`
    ).join('');
    const activeClass = n.id === currentNoteId ? ' active' : '';
    return `
      <li class="note-item${activeClass}" data-id="${n.id}">
        <div class="note-title">${escapeHtml(n.title) || 'Untitled'}</div>
        <div class="note-meta"><span>${date}</span></div>
        <div class="note-tags">${tagsHtml}</div>
      </li>`;
  }).join('');

  $$('#note-list li').forEach(li => {
    li.addEventListener('click', () => selectNote(li.dataset.id));
  });
}

async function selectNote(id) {
  currentNoteId = id;
  const note = await api(`/notes/${id}`);
  renderEditor(note);
  loadNotes();
}

function renderEditor(note) {
  $('#editor-placeholder').style.display = 'none';
  $('#editor-container').style.display = 'flex';
  $('#note-title').value = note.title;
  renderNoteTagsDisplay(note.tags || []);

  if (simplemde) {
    simplemde.value(note.content || '');
  } else {
    simplemde = new SimpleMDE({
      element: $('#note-content'),
      spellChecker: false,
      placeholder: 'Write your knowledge here...',
      autosave: { enabled: false },
      toolbar: [
        'bold', 'italic', 'heading', '|',
        'quote', 'unordered-list', 'ordered-list', '|',
        'link', 'image', '|',
        'preview', 'side-by-side', 'fullscreen', '|',
        'guide'
      ]
    });
    simplemde.value(note.content || '');
  }
}

function renderNoteTagsDisplay(tags) {
  $('#note-tags-display').innerHTML = tags.map(t => `
    <span class="tag-badge">
      #${escapeHtml(t.name)}
      <span class="remove-tag" data-tag="${escapeHtml(t.name)}">&times;</span>
    </span>
  `).join('');

  $$('#note-tags-display .remove-tag').forEach(el => {
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      removeTagFromCurrentNote(el.dataset.tag);
    });
  });
}

function clearEditor() {
  currentNoteId = null;
  $('#editor-container').style.display = 'none';
  $('#editor-placeholder').style.display = 'flex';
  if (simplemde) {
    simplemde.toTextArea();
    simplemde = null;
  }
}

async function createNewNote() {
  const note = await api('/notes', {
    method: 'POST',
    body: JSON.stringify({ title: 'Untitled', content: '', tags: [] })
  });
  currentNoteId = note.id;
  currentTagFilter = null;
  searchQuery = '';
  $('#search-input').value = '';
  await loadNotes();
  await selectNote(note.id);
  $('#note-title').focus();
  $('#note-title').select();
}

async function saveCurrentNote() {
  if (!currentNoteId) return;
  const title = $('#note-title').value.trim();
  const content = simplemde ? simplemde.value() : '';
  const tags = getCurrentNoteTags();

  const status = $('#save-status');
  status.textContent = 'Saving...';
  await api(`/notes/${currentNoteId}`, {
    method: 'PUT',
    body: JSON.stringify({ title, content, tags })
  });
  status.textContent = 'Saved';
  setTimeout(() => { status.textContent = ''; }, 1500);

  await loadNotes();
  await loadTags();
}

async function autoSave() {
  if (!currentNoteId) return;
  const title = $('#note-title').value.trim();
  const content = simplemde ? simplemde.value() : '';
  const tags = getCurrentNoteTags();

  const status = $('#save-status');
  status.textContent = 'Auto-saving...';
  await api(`/notes/${currentNoteId}`, {
    method: 'PUT',
    body: JSON.stringify({ title, content, tags })
  });
  status.textContent = 'Saved';
  setTimeout(() => { status.textContent = ''; }, 1200);
}

async function deleteCurrentNote() {
  if (!currentNoteId) return;
  if (!confirm('Delete this note?')) return;

  await api(`/notes/${currentNoteId}`, { method: 'DELETE' });
  clearEditor();
  await loadNotes();
  await loadTags();
}

function getCurrentNoteTags() {
  const badges = $$('#note-tags-display .tag-badge');
  return Array.from(badges).map(b => b.textContent.replace('#', '').replace('×', '').trim());
}

async function removeTagFromCurrentNote(tagName) {
  if (!currentNoteId) return;
  const note = await api(`/notes/${currentNoteId}`);
  const newTags = (note.tags || []).filter(t => t.name !== tagName).map(t => t.name);
  await api(`/notes/${currentNoteId}`, {
    method: 'PUT',
    body: JSON.stringify({ tags: newTags })
  });
  renderNoteTagsDisplay(newTags.map(n => ({ name: n })));
  await loadNotes();
  await loadTags();
}

function onNoteTagKey(e) {
  if (e.key === 'Enter' || e.key === ',') {
    e.preventDefault();
    const value = $('#note-tags-input').value.trim();
    if (!value) return;
    const tags = value.split(',').map(s => s.trim()).filter(Boolean);
    $('#note-tags-input').value = '';
    addTagsToCurrentNote(tags);
  }
}

async function addTagsToCurrentNote(tagNames) {
  if (!currentNoteId) return;
  const note = await api(`/notes/${currentNoteId}`);
  const existing = (note.tags || []).map(t => t.name);
  const merged = [...new Set([...existing, ...tagNames])];
  await api(`/notes/${currentNoteId}`, {
    method: 'PUT',
    body: JSON.stringify({ tags: merged })
  });
  renderNoteTagsDisplay(merged.map(n => ({ name: n })));
  await loadNotes();
  await loadTags();
}

// --- Tags ---
async function loadTags() {
  const tags = await api('/tags');
  renderTagList(tags);
}

function renderTagList(tags) {
  const list = $('#tag-list');
  list.innerHTML = tags.map(t => {
    const activeClass = currentTagFilter === t.name ? ' active' : '';
    return `
      <li class="${activeClass}" data-tag="${escapeHtml(t.name)}">
        #${escapeHtml(t.name)}
        <span class="tag-count">${t.note_count}</span>
        <span class="tag-delete" data-tag-id="${t.id}">&times;</span>
      </li>`;
  }).join('');

  $$('#tag-list li').forEach(li => {
    li.addEventListener('click', (e) => {
      if (e.target.classList.contains('tag-delete')) return;
      currentTagFilter = currentTagFilter === li.dataset.tag ? null : li.dataset.tag;
      searchQuery = '';
      $('#search-input').value = '';
      loadTags();
      loadNotes();
    });
  });

  $$('#tag-list .tag-delete').forEach(el => {
    el.addEventListener('click', async (e) => {
      e.stopPropagation();
      const tagId = parseInt(el.dataset.tagId);
      await api(`/tags/${tagId}`, { method: 'DELETE' });
      if (currentTagFilter) {
        const tagName = el.closest('li').dataset.tag;
        if (currentTagFilter === tagName) currentTagFilter = null;
      }
      await loadTags();
      await loadNotes();
    });
  });
}

async function onAddTagKey(e) {
  if (e.key === 'Enter') {
    e.preventDefault();
    const name = $('#new-tag-input').value.trim();
    if (!name) return;
    await api('/tags', { method: 'POST', body: JSON.stringify({ name }) });
    $('#new-tag-input').value = '';
    await loadTags();
  }
}

// --- Search ---
function onSearch() {
  searchQuery = $('#search-input').value.trim();
  currentTagFilter = null;
  loadTags();
  loadNotes();
}

// --- Utils ---
function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function debounce(fn, delay) {
  let timer;
  return function(...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), delay);
  };
}

// --- Start ---
document.addEventListener('DOMContentLoaded', init);
