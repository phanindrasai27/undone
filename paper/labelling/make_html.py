#!/usr/bin/env python3
"""Assemble the labelling screen: one self-contained HTML file, no server, no dependency.

    python3 paper/labelling/make_html.py        # writes docs/labelling/index.html

The page embeds the queue and every case, so it works offline on a phone after the first load.
It saves after every answer in localStorage and resumes where it stopped, and at the end it
prints the labels as JSON for the labeller to paste back.

Nothing in the page knows the answer: no tier, no catchable_by, no truth line, and no case is
marked as a repeat.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "docs", "labelling", "index.html")

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>undone: label one revert at a time</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; background: #111315; color: #e6e6e6;
         font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  header { position: sticky; top: 0; background: #16181b; border-bottom: 1px solid #2a2d31;
           padding: 10px 14px; display: flex; align-items: center; gap: 12px; z-index: 5; }
  header .bar { flex: 1; height: 6px; background: #24272b; border-radius: 3px; overflow: hidden; }
  header .bar > i { display: block; height: 100%; width: 0; background: #4c9a6a; }
  header .count { font-variant-numeric: tabular-nums; color: #9aa0a6; font-size: 14px; }
  main { max-width: 900px; margin: 0 auto; padding: 16px 14px 120px; }
  h1 { font-size: 20px; margin: 18px 0 6px; }
  h2 { font-size: 15px; text-transform: uppercase; letter-spacing: .06em; color: #9aa0a6;
       margin: 22px 0 6px; font-weight: 600; }
  .meta { color: #9aa0a6; font-size: 14px; }
  pre { background: #16181b; border: 1px solid #2a2d31; border-radius: 8px; padding: 12px;
        font: 12.5px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace;
        /* wrap rather than clip: on a phone a clipped line looks like a truncated one, and a
           labeller who cannot see the whole line is guessing */
        white-space: pre-wrap; overflow-wrap: anywhere; }
  .msg { white-space: pre-wrap; background: #16181b; border: 1px solid #2a2d31;
         border-radius: 8px; padding: 12px; }
  .add { color: #7ec699; } .del { color: #e08585; } .hunk { color: #6ea8d8; }
  details { margin: 8px 0; background: #16181b; border: 1px solid #2a2d31; border-radius: 8px; padding: 10px 12px; }
  summary { cursor: pointer; color: #cfd3d6; }
  .q { position: fixed; left: 0; right: 0; bottom: 0; background: #16181b;
       border-top: 1px solid #2a2d31; padding: 10px 14px; }
  .q .row { max-width: 900px; margin: 0 auto; display: flex; gap: 8px; flex-wrap: wrap; }
  button { font: inherit; padding: 9px 14px; border-radius: 8px; border: 1px solid #3a3e43;
           background: #22262a; color: #e6e6e6; }
  button.on { background: #2e6b47; border-color: #3f8f5f; }
  button.ghost { background: transparent; }
  .ask { max-width: 900px; margin: 0 auto 8px; color: #9aa0a6; font-size: 14px; }
  textarea { width: 100%; min-height: 90px; background: #16181b; color: #e6e6e6;
             border: 1px solid #2a2d31; border-radius: 8px; padding: 10px; font: inherit; }
  .skip { color: #d8b36a; }
  .done { margin-top: 20px; }
  a { color: #7fb2e5; }
</style>
</head>
<body>
<header>
  <div class="bar"><i id="bar"></i></div>
  <div class="count" id="count"></div>
</header>
<main id="main"></main>
<div class="q" id="q" hidden>
  <div class="ask" id="ask"></div>
  <div class="row" id="choices"></div>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
(function () {
  var DATA = JSON.parse(document.getElementById('data').textContent);
  var KEY = 'undone-labels-v1';
  var state = JSON.parse(localStorage.getItem(KEY) || '{"answers":{},"started":null}');

  function save() { localStorage.setItem(KEY, JSON.stringify(state)); }
  function esc(s) { return (s || '').replace(/[&<>]/g, function (c) {
    return {'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]; }); }

  function diffHtml(text) {
    return text.split('\\n').map(function (line) {
      var cls = line.indexOf('+++') === 0 || line.indexOf('---') === 0 ? '' :
                line.charAt(0) === '+' ? 'add' :
                line.charAt(0) === '-' ? 'del' :
                line.indexOf('@@') === 0 ? 'hunk' : '';
      return cls ? '<span class="' + cls + '">' + esc(line) + '</span>' : esc(line);
    }).join('\\n');
  }

  function slotId(i) { return DATA.queue[i].case + (DATA.queue[i].repeat ? ':r' : ''); }
  function nextIndex() {
    for (var i = 0; i < DATA.queue.length; i++) if (!state.answers[slotId(i)]) return i;
    return DATA.queue.length;
  }

  function render() {
    var i = nextIndex();
    var main = document.getElementById('main');
    var q = document.getElementById('q');
    document.getElementById('count').textContent = Math.min(i + (i < DATA.queue.length ? 1 : 0), DATA.queue.length) + ' / ' + DATA.queue.length;
    document.getElementById('bar').style.width = (100 * Object.keys(state.answers).length / DATA.queue.length) + '%';

    if (i >= DATA.queue.length) { finish(main, q); return; }
    if (!state.started) { state.started = new Date().toISOString(); save(); }

    var c = DATA.cases[DATA.queue[i].case];
    var html = '';
    html += '<div class="meta">' + esc(c.repo) + ' &middot; ' + esc(c.language) +
            ' &middot; change merged ' + esc(c.bad_date) + ', reverted ' + esc(c.revert_date) + '</div>';
    html += '<h1>' + esc(c.bad_subject) + '</h1>';
    var body = c.revert_body || '';
    var first = body.split('\\n')[0].trim();
    if (first && c.revert_subject && first.toLowerCase() === c.revert_subject.trim().toLowerCase()) {
      body = body.split('\\n').slice(1).join('\\n').replace(/^\\s+/, '');
    }
    html += '<h2>The revert</h2><div class="msg">' + esc(c.revert_subject) + (body ? '\\n\\n' + esc(body) : '') + '</div>';
    if (c.record && c.record.length) {
      html += '<h2>What the project said around it</h2>';
      c.record.forEach(function (r) {
        html += '<details><summary>' + esc(r.kind) + ' #' + r.number + ': ' + esc(r.title) + '</summary>';
        html += '<div class="msg">' + esc(r.body || '(no body)') + '</div>';
        (r.comments || []).forEach(function (cm) {
          html += '<div class="msg" style="margin-top:8px"><b>@' + esc(cm.by) + '</b>\\n' + esc(cm.body) + '</div>';
        });
        html += '</details>';
      });
    }
    html += '<h2>The change</h2>';
    html += '<details><summary>' + c.paths.length + ' file' + (c.paths.length === 1 ? '' : 's') +
            ' touched</summary><div class="msg">' + esc(c.paths.join('\\n')) + '</div></details>';
    if (c.diff_truncated) {
      var pct = Math.round(100 * c.diff_shown_chars / c.diff_total_chars);
      var missing = Math.max(0, c.files_total - c.files_shown);
      html += '<div class="msg" style="margin-top:8px;border-color:#5a4a2a;color:#e0c07a">' +
              'This diff was cut at ' + c.diff_shown_chars.toLocaleString() + ' of ' +
              c.diff_total_chars.toLocaleString() + ' characters: you are seeing the first ' +
              pct + '% of it, which covers ' + c.files_shown + ' of ' + c.files_total +
              ' files. The ' + missing + ' file(s) not shown come later in the change. ' +
              'Decide from what is here, and say in the note if the part you cannot see could ' +
              'change your answer.</div>';
    }
    html += '<pre>' + diffHtml(c.diff) + '</pre>';
    main.innerHTML = html;
    window.scrollTo(0, 0);
    ask(i, c);
  }

  function ask(i, c) {
    var q = document.getElementById('q');
    var ask = document.getElementById('ask');
    var choices = document.getElementById('choices');
    q.hidden = false;
    ask.textContent = 'Is the reason the project gives an accurate description of what was wrong?';
    choices.innerHTML = '';
    var opts = [['accurate', 'Yes, accurate'], ['partly', 'Partly'], ['not_a_defect', 'No, not a defect'],
                ['cannot_tell', 'Cannot tell from this']];
    opts.forEach(function (o) {
      var b = document.createElement('button');
      b.textContent = o[1];
      b.onclick = function () { answer(i, 'reason_accuracy', o[0]); };
      choices.appendChild(b);
    });
    var skip = document.createElement('button');
    skip.className = 'ghost skip';
    skip.textContent = 'Skip this case';
    skip.onclick = function () {
      var why = prompt('Why can this case not be decided from what is here?');
      if (why === null) return;
      state.answers[slotId(i)] = {case: DATA.queue[i].case, repeat: DATA.queue[i].repeat,
                                  skipped: true, why: why};
      save(); render();
    };
    choices.appendChild(skip);
  }

  function answer(i, field, value) {
    var slot = slotId(i);
    var a = state.answers[slot] || {case: DATA.queue[i].case, repeat: DATA.queue[i].repeat};
    a[field] = value;
    state.answers[slot] = a;
    save();
    if (field === 'reason_accuracy') {
      var ask = document.getElementById('ask');
      var choices = document.getElementById('choices');
      ask.textContent = 'What could have caught this change before merge?';
      choices.innerHTML = '';
      [['project_suite', "The project's own suite"], ['downstream_suite', "A downstream project's suite"],
       ['static_check', 'A static check'], ['none_not_a_defect', 'Nothing, it was not a defect'],
       ['cannot_tell', 'Cannot tell from this']].forEach(function (o) {
        var b = document.createElement('button');
        b.textContent = o[1];
        b.onclick = function () { noteThenNext(i, o[0]); };
        choices.appendChild(b);
      });
    }
  }

  function noteThenNext(i, value) {
    var slot = slotId(i);
    var a = state.answers[slot] || {case: DATA.queue[i].case, repeat: DATA.queue[i].repeat};
    a.catchable_by = value;
    state.answers[slot] = a;
    save();
    var ask = document.getElementById('ask');
    var choices = document.getElementById('choices');
    ask.textContent = 'Anything to add? (optional, one line)';
    choices.innerHTML = '';
    var input = document.createElement('input');
    input.type = 'text';
    input.placeholder = 'note';
    input.style.cssText = 'flex:1;min-width:220px;padding:9px 12px;border-radius:8px;border:1px solid #3a3e43;background:#16181b;color:#e6e6e6;font:inherit';
    var next = document.createElement('button');
    next.textContent = 'Next';
    next.className = 'on';
    next.onclick = function () { a.note = input.value.trim(); save(); render(); };
    choices.appendChild(input);
    choices.appendChild(next);
    input.focus();
  }

  function finish(main, q) {
    q.hidden = true;
    document.getElementById('count').textContent = DATA.queue.length + ' / ' + DATA.queue.length;
    document.getElementById('bar').style.width = '100%';
    var out = {labeller: '', started: state.started, finished: new Date().toISOString(),
               queue_length: DATA.queue.length,
               answers: Object.keys(state.answers).map(function (k) { return state.answers[k]; })};
    var json = JSON.stringify(out, null, 1);
    main.innerHTML = '<h1>Done</h1><p class="meta">' + out.answers.length + ' of ' +
      DATA.queue.length + ' screens answered. Put your name in the box, then copy the JSON and send it back.</p>' +
      '<p><input id="who" placeholder="your name" style="padding:9px 12px;border-radius:8px;border:1px solid #3a3e43;background:#16181b;color:#e6e6e6;font:inherit"></p>' +
      '<textarea id="out" spellcheck="false"></textarea>' +
      '<p><button id="copy" class="on">Copy JSON</button> <button id="reset" class="ghost">Start over</button></p>' +
      '<p class="meta">Nothing leaves this page until you copy it. It is saved in this browser as you go.</p>';
    var ta = document.getElementById('out');
    ta.value = json;
    document.getElementById('who').oninput = function (e) {
      out.labeller = e.target.value;
      ta.value = JSON.stringify(out, null, 1);
    };
    document.getElementById('copy').onclick = function () {
      ta.select(); document.execCommand('copy');
      this.textContent = 'Copied';
    };
    document.getElementById('reset').onclick = function () {
      if (confirm('Throw away every answer on this device?')) {
        localStorage.removeItem(KEY); location.reload();
      }
    };
  }

  render();
})();
</script>
</body>
</html>
"""


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="write a one-screen page for this case, for inspection")
    ap.add_argument("--out", default=OUT, help="where to write (default docs/labelling/index.html)")
    args = ap.parse_args()
    cases = json.load(open(os.path.join(ROOT, "paper", "labelling", "cases.json"), encoding="utf-8"))
    data = json.load(open(os.path.join(ROOT, "paper", "labelling", "cases-data.json"), encoding="utf-8"))
    missing = [s["case"] for s in cases["queue"] if s["case"] not in data["cases"]]
    if missing:
        raise SystemExit("no case data for: " + ", ".join(missing[:5]))
    queue = cases["queue"]
    if args.only:
        if args.only not in data["cases"]:
            raise SystemExit("no such case: " + args.only)
        queue = [{"case": args.only, "repeat": False}]
    payload = {"queue": queue, "cases": data["cases"], "diff_cap": data["diff_cap"]}
    html = PAGE.replace("__DATA__", json.dumps(payload, separators=(",", ":"), sort_keys=True)
                        .replace("</", "<\\/"))
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("wrote %s (%.0f KB, %d screens)" % (out, os.path.getsize(out) / 1024.0, len(queue)))


if __name__ == "__main__":
    main()
