/* YGOMath phone PIN page. */
(function () {
  'use strict';
  var f = document.getElementById('f'), pin = document.getElementById('pin'), go = document.getElementById('go'), msg = document.getElementById('msg');
  function say(t) { msg.textContent = t; }
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var v = pin.value.replace(/\D/g, '');
    if (v.length !== 6) { say('The PIN has 6 digits.'); pin.focus(); return; }
    go.disabled = true;
    say('');
    fetch('/api/login', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pin: v }) })
      .then(function (res) {
        return res.text().then(function (t) {
          var d = null;
          try { d = t ? JSON.parse(t) : null; } catch (x) { d = null; }
          if (res.ok) { location.replace('/'); return; }
          go.disabled = false;
          pin.value = '';
          pin.focus();
          say(d && typeof d.error === 'string' && d.error ? d.error
            : res.status === 429 ? 'Too many wrong tries. Wait a few minutes, then try again.' : 'Wrong PIN. Try again.');
        });
      }, function () {
        go.disabled = false;
        say('Can\'t reach YGOMath on the PC. Check that it is running and Tailscale is on.');
      });
  });
  pin.addEventListener('input', function () { say(''); });
})();
