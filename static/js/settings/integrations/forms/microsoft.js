// Microsoft 365 calendar and Microsoft To Do connect forms (OAuth, nothing to type).

import { esc } from '../../html.js';
import { byId as el } from '../../dom.js';

// ── Microsoft 365 calendar (OAuth, no credentials to type) ──
export async function showMsGraphForm({ formEl }) {
  let configured = false;
  try {
    const r = await fetch('/api/calendar/config/microsoft', { credentials: 'same-origin' });
    if (r.ok) configured = !!(await r.json()).configured;
  } catch (_) {}

  const icon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color:var(--accent, var(--red));flex-shrink:0;"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/><path d="m9 16 2 2 4-4"/></svg>';

  // Without the app registration there is nothing to redirect to, so say
  // what is missing instead of bouncing the user to a Microsoft error.
  const notice = configured
    ? 'Events sync both ways: changes made in Outlook appear in Odysseus, and events you create here are written back to your Microsoft calendar.'
    : 'MICROSOFT_OAUTH_CLIENT_ID is not set. Add the app registration credentials to your .env and restart Odysseus, then connect.';

  formEl.innerHTML = `
    <div class="admin-card" style="margin-top:8px">
      <h2 style="font-size:13px;display:flex;align-items:center;gap:6px;">${icon}Connect Microsoft 365 Calendar</h2>
      <div class="settings-col">
        <div style="font-size:11px;opacity:0.8;line-height:1.5;margin-bottom:4px;">${esc(notice)}</div>
        <div style="font-size:11px;opacity:0.65;line-height:1.5;">Your Microsoft password never reaches Odysseus — sign-in happens on Microsoft and only a revocable token is stored. The app registration needs the delegated Microsoft Graph permission <strong>Calendars.ReadWrite</strong>.</div>
        <div class="settings-row" style="margin-top:12px;align-items:center;justify-content:flex-end;gap:6px;">
          <span id="uf-msgraph-msg" style="font-size:11px;flex:1;margin-right:8px"></span>
          <button class="admin-btn-add" id="uf-msgraph-connect" ${configured ? '' : 'disabled'} style="display:inline-flex;align-items:center;gap:5px;background:transparent;color:var(--accent, var(--red));border-color:color-mix(in srgb, var(--accent, var(--red)) 45%, var(--border));font-weight:600;${configured ? '' : 'opacity:0.45;cursor:not-allowed;'}">Connect with Microsoft</button>
          <button class="admin-btn-add" id="uf-msgraph-cancel" style="display:inline-flex;align-items:center;gap:5px;background:transparent;color:var(--accent, var(--red));border-color:color-mix(in srgb, var(--accent, var(--red)) 45%, var(--border));">Cancel</button>
        </div>
      </div>
    </div>`;

  el('uf-msgraph-cancel').addEventListener('click', () => { formEl.style.display = 'none'; });
  el('uf-msgraph-connect').addEventListener('click', () => {
    if (!configured) return;
    window.location.href = '/api/calendar/oauth/microsoft/authorize';
  });
}

// ── Microsoft To Do (OAuth, no credentials to type) ──
export async function showMsTodoForm({ formEl }) {
  let configured = false;
  try {
    const r = await fetch('/api/notes/config/microsoft', { credentials: 'same-origin' });
    if (r.ok) configured = !!(await r.json()).configured;
  } catch (_) {}

  const icon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color:var(--accent, var(--red));flex-shrink:0;"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>';

  // Without the app registration there is nothing to redirect to, so say
  // what is missing instead of bouncing the user to a Microsoft error.
  const notice = configured
    ? 'Your To Do tasks appear in Notes and sync both ways: ticking one off here completes it in To Do, and a task added on your phone shows up here. Each To Do list becomes a tag.'
    : 'MICROSOFT_OAUTH_CLIENT_ID is not set. Add the app registration credentials to your .env and restart Odysseus, then connect.';

  formEl.innerHTML = `
    <div class="admin-card" style="margin-top:8px">
      <h2 style="font-size:13px;display:flex;align-items:center;gap:6px;">${icon}Connect Microsoft To Do</h2>
      <div class="settings-col">
        <div style="font-size:11px;opacity:0.8;line-height:1.5;margin-bottom:4px;">${esc(notice)}</div>
        <div style="font-size:11px;opacity:0.65;line-height:1.5;">Your Microsoft password never reaches Odysseus — sign-in happens on Microsoft and only a revocable token is stored. The app registration needs the delegated Microsoft Graph permission <strong>Tasks.ReadWrite</strong>.</div>
        <div class="settings-row" style="margin-top:12px;align-items:center;justify-content:flex-end;gap:6px;">
          <span id="uf-mstodo-msg" style="font-size:11px;flex:1;margin-right:8px"></span>
          <button class="admin-btn-add" id="uf-mstodo-connect" ${configured ? '' : 'disabled'} style="display:inline-flex;align-items:center;gap:5px;background:transparent;color:var(--accent, var(--red));border-color:color-mix(in srgb, var(--accent, var(--red)) 45%, var(--border));font-weight:600;${configured ? '' : 'opacity:0.45;cursor:not-allowed;'}">Connect with Microsoft</button>
          <button class="admin-btn-add" id="uf-mstodo-cancel" style="display:inline-flex;align-items:center;gap:5px;background:transparent;color:var(--accent, var(--red));border-color:color-mix(in srgb, var(--accent, var(--red)) 45%, var(--border));">Cancel</button>
        </div>
      </div>
    </div>`;

  el('uf-mstodo-cancel').addEventListener('click', () => { formEl.style.display = 'none'; });
  el('uf-mstodo-connect').addEventListener('click', () => {
    if (!configured) return;
    window.location.href = '/api/notes/oauth/microsoft/authorize';
  });
}

