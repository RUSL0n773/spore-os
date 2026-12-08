(() => {
  const MAX_ATTEMPTS = 3;
  const LOCKOUT_SECONDS = 10;

  let isLoginMode = false;
  let currentUser = null;
  let selectedSessionKey = null;
  let failedAttempts = 0;
  let lockoutTimer = null;
  let pendingPower = null;
  let isLockMode = false;

  const sysLocale = navigator.language || 'ru-RU';

  // Загрузка цветов и обоев из theme.json
  async function loadTheme() {
    const isRealLightDM = typeof window.lightdm !== 'undefined' && !window.lightdm._isMock;
    const configUrl = isRealLightDM ? 'file:///etc/spore/theme.json' : './theme.json';
    const wpBase = isRealLightDM ? 'file:///usr/share/spore/wallpapers/' : './assets/wallpapers/';

    try {
      const res = await fetch(configUrl);
      if (!res.ok) return;
      const cfg = await res.json();
      const root = document.documentElement;

      if (cfg.accent) root.style.setProperty('--accent', cfg.accent);
      if (cfg.colors) {
        if (cfg.colors.bg) root.style.setProperty('--bg', cfg.colors.bg);
        if (cfg.colors.surface) root.style.setProperty('--surface', cfg.colors.surface);
        if (cfg.colors.panel) root.style.setProperty('--panel', cfg.colors.panel);
        if (cfg.colors.text) root.style.setProperty('--text', cfg.colors.text);
        if (cfg.colors.text_dim) root.style.setProperty('--text-dim', cfg.colors.text_dim);
        if (cfg.colors.border) root.style.setProperty('--border', cfg.colors.border);
      }

      const wpEl = document.getElementById('wallpaper');
      if (cfg.wallpaper) {
        const wpUrl = cfg.wallpaper.startsWith('/') || cfg.wallpaper.startsWith('file://')
          ? cfg.wallpaper
          : `${wpBase}${cfg.wallpaper}`;
        const tester = new Image();
        tester.onload = () => { wpEl.style.backgroundImage = `url("${wpUrl}")`; };
        tester.onerror = () => { wpEl.style.backgroundImage = `url("${wpBase}wallpaper.svg")`; };
        tester.src = wpUrl;
      }
    } catch (_) {}
  }

  // Часы (24ч) и дата из системной локали
  function updateDateTime() {
    const now = new Date();
    const timeStr = now.toLocaleTimeString(sysLocale, {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    });
    const dateStr = now.toLocaleDateString(sysLocale, {
      weekday: 'long',
      day: 'numeric',
      month: 'long'
    });

    document.getElementById('idle-clock').textContent = timeStr;
    document.getElementById('idle-date').textContent = dateStr;
    document.getElementById('login-clock').textContent = timeStr;
    document.getElementById('login-date').textContent = dateStr;
  }

  function closePopups() {
    document.getElementById('user-menu').hidden = true;
    document.getElementById('session-menu').hidden = true;
  }

  function enterLoginMode() {
    if (isLoginMode) return;
    isLoginMode = true;
    closePopups();
    document.body.classList.add('is-login');
    setTimeout(() => {
      const pwd = document.getElementById('password');
      if (!pwd.disabled) pwd.focus();
    }, 120);
  }

  function exitLoginMode() {
    if (!isLoginMode || !document.getElementById('confirm-backdrop').hidden) return;
    isLoginMode = false;
    closePopups();
    document.body.classList.remove('is-login');
    const pwd = document.getElementById('password');
    pwd.value = '';
    document.getElementById('submit').disabled = true;
    if (!lockoutTimer) {
      document.getElementById('error-msg').textContent = '';
      document.getElementById('password-wrap').classList.remove('is-error');
    }
  }

  function initGreeter() {
    const params = new URLSearchParams(window.location.search);

    if (typeof window.lightdm === 'undefined') {
      window.lightdm = {
        _isMock: true,
        lock_hint: params.get('lock') === '1',
        users: [
          { username: 'rusl0n', display_name: 'rusl0n', image: '', logged_in: true },
          { username: 'guest', display_name: 'Гость', image: '', logged_in: false },
          { username: 'dev', display_name: 'Разработчик', image: '', logged_in: false }
        ],
        sessions: [
          { key: 'xfce', name: 'Xfce' },
          { key: 'awesome', name: 'Awesome WM' }
        ],
        default_session: 'xfce',
        layouts: [
          { name: 'us', short_description: 'EN' },
          { name: 'ru', short_description: 'RU' }
        ],
        layout: { name: 'us', short_description: 'EN' },
        is_authenticated: false,
        authenticate: () => {},
        respond: (pwd) => {
          setTimeout(() => {
            window.lightdm.is_authenticated = (pwd === 'test');
            window.authentication_complete();
          }, 180);
        },
        start_session: (session) => {
          alert(`Успешный вход! Сессия: ${session}`);
          document.body.classList.remove('is-entering');
        },
        suspend: () => alert('Действие: Сон'),
        restart: () => alert('Действие: Перезагрузка'),
        shutdown: () => alert('Действие: Выключение')
      };
    }

    isLockMode = Boolean(lightdm.lock_hint) || params.get('lock') === '1';

    const users = lightdm.users || [];
    const sessions = lightdm.sessions || [];
    const userDockItem = document.getElementById('user-dock-item');
    const sessionDockItem = document.getElementById('session-dock-item');
    const userMenu = document.getElementById('user-menu');
    const sessionMenu = document.getElementById('session-menu');

    // В режиме блокировки / после сна фиксируем активную сессию пользователя
    const activeLoggedInUser = users.find(u => u.logged_in);
    const savedUser = localStorage.getItem('spore_last_user');
    const initialUser = (isLockMode && activeLoggedInUser)
      ? activeLoggedInUser.username
      : (activeLoggedInUser
          ? activeLoggedInUser.username
          : (users.find(u => u.username === savedUser) ? savedUser : (users[0] && users[0].username)));

    if (initialUser) selectUser(initialUser);

    if (isLockMode || users.length <= 1) {
      userDockItem.hidden = true;
    } else {
      users.forEach(u => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'popup-option';
        btn.textContent = u.display_name || u.username;
        btn.addEventListener('click', e => {
          e.stopPropagation();
          localStorage.setItem('spore_last_user', u.username);
          selectUser(u.username);
          closePopups();
          document.getElementById('password').focus();
        });
        userMenu.appendChild(btn);
      });

      document.getElementById('user-btn').addEventListener('click', e => {
        e.stopPropagation();
        const wasHidden = userMenu.hidden;
        closePopups();
        userMenu.hidden = !wasHidden;
      });
    }

    const savedSession = localStorage.getItem('spore_last_session');
    const initialSession = sessions.find(s => s.key === savedSession)
      ? savedSession
      : (lightdm.default_session || (sessions[0] && sessions[0].key));

    selectedSessionKey = initialSession;
    const activeSessionObj = sessions.find(s => s.key === selectedSessionKey);
    if (activeSessionObj) {
      document.getElementById('session-dock-label').textContent = activeSessionObj.name;
    }

    if (isLockMode || sessions.length <= 1) {
      sessionDockItem.hidden = true;
    } else {
      sessions.forEach(s => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'popup-option';
        btn.dataset.key = s.key;
        btn.textContent = s.name;
        if (s.key === selectedSessionKey) btn.classList.add('is-selected');

        btn.addEventListener('click', e => {
          e.stopPropagation();
          selectedSessionKey = s.key;
          localStorage.setItem('spore_last_session', s.key);
          document.getElementById('session-dock-label').textContent = s.name;
          sessionMenu.querySelectorAll('.popup-option').forEach(el =>
            el.classList.toggle('is-selected', el.dataset.key === s.key)
          );
          closePopups();
          document.getElementById('password').focus();
        });
        sessionMenu.appendChild(btn);
      });

      document.getElementById('session-btn').addEventListener('click', e => {
        e.stopPropagation();
        const wasHidden = sessionMenu.hidden;
        closePopups();
        sessionMenu.hidden = !wasHidden;
      });
    }

    initLayouts();
    initPowerDock();
  }

  function selectUser(username) {
    currentUser = (lightdm.users || []).find(u => u.username === username);
    if (!currentUser) return;

    const name = currentUser.display_name || currentUser.username;
    document.getElementById('username').textContent = name;
    document.getElementById('user-dock-label').textContent = name;
    document.getElementById('avatar-letter').textContent = name.charAt(0).toUpperCase();

    const img = document.getElementById('avatar-img');
    const letter = document.getElementById('avatar-letter');
    if (currentUser.image) {
      img.src = currentUser.image;
      img.hidden = false;
      letter.hidden = true;
    } else {
      img.hidden = true;
      letter.hidden = false;
    }

    lightdm.authenticate(currentUser.username);
  }

  function initLayouts() {
    const layouts = (lightdm.layouts && lightdm.layouts.length)
      ? lightdm.layouts
      : [{ name: 'us', short_description: 'EN' }, { name: 'ru', short_description: 'RU' }];

    let idx = 0;
    const codeEl = document.getElementById('layout-code');
    const render = () => {
      const cur = lightdm.layout || layouts[idx];
      codeEl.textContent = (cur.short_description || cur.name || 'EN').slice(0, 2).toUpperCase();
    };
    render();

    document.getElementById('layout-btn').addEventListener('click', e => {
      e.stopPropagation();
      closePopups();
      idx = (idx + 1) % layouts.length;
      lightdm.layout = layouts[idx];
      render();
      document.getElementById('password').focus();
    });
  }

  function initPowerDock() {
    document.getElementById('sleep-btn').addEventListener('click', e => {
      e.stopPropagation();
      closePopups();
      if (lightdm.suspend) lightdm.suspend();
    });

    document.getElementById('restart-btn').addEventListener('click', e => {
      e.stopPropagation();
      closePopups();
      openConfirm('restart');
    });

    document.getElementById('shutdown-btn').addEventListener('click', e => {
      e.stopPropagation();
      closePopups();
      openConfirm('shutdown');
    });

    document.getElementById('confirm-cancel').addEventListener('click', closeConfirm);
    document.getElementById('confirm-ok').addEventListener('click', () => {
      const action = pendingPower;
      closeConfirm();
      if (action === 'restart' && lightdm.restart) lightdm.restart();
      if (action === 'shutdown' && lightdm.shutdown) lightdm.shutdown();
    });
  }

  function openConfirm(action) {
    pendingPower = action;
    const backdrop = document.getElementById('confirm-backdrop');
    const title = document.getElementById('confirm-title');
    const desc = document.getElementById('confirm-desc');
    const okBtn = document.getElementById('confirm-ok');

    if (action === 'shutdown') {
      title.textContent = 'Выключить компьютер?';
      okBtn.textContent = 'Выключить';
    } else {
      title.textContent = 'Перезагрузить компьютер?';
      okBtn.textContent = 'Перезагрузить';
    }

    desc.hidden = !isLockMode;
    backdrop.hidden = false;
    document.getElementById('confirm-cancel').focus();
  }

  function closeConfirm() {
    pendingPower = null;
    document.getElementById('confirm-backdrop').hidden = true;
    if (isLoginMode) document.getElementById('password').focus();
  }

  function startLockout(seconds) {
    const wrap = document.getElementById('password-wrap');
    const input = document.getElementById('password');
    const submit = document.getElementById('submit');
    const errEl = document.getElementById('error-msg');

    wrap.classList.add('is-disabled');
    input.disabled = true;
    submit.disabled = true;

    let left = seconds;
    errEl.textContent = `Неверный пароль. Повтор через ${left} с`;

    lockoutTimer = setInterval(() => {
      left -= 1;
      if (left <= 0) {
        clearInterval(lockoutTimer);
        lockoutTimer = null;
        wrap.classList.remove('is-disabled');
        input.disabled = false;
        errEl.textContent = '';
        input.focus();
      } else {
        errEl.textContent = `Неверный пароль. Повтор через ${left} с`;
      }
    }, 1000);
  }

  window.authentication_complete = function () {
    const wrap = document.getElementById('password-wrap');
    const input = document.getElementById('password');
    const submit = document.getElementById('submit');
    const errEl = document.getElementById('error-msg');

    if (lightdm.is_authenticated) {
      failedAttempts = 0;
      document.body.classList.add('is-entering');
      if (selectedSessionKey) {
        localStorage.setItem('spore_last_session', selectedSessionKey);
      }
      setTimeout(() => lightdm.start_session(selectedSessionKey), 320);
      return;
    }

    failedAttempts += 1;
    input.value = '';
    submit.disabled = true;

    wrap.classList.remove('is-error');
    void wrap.offsetWidth;
    wrap.classList.add('is-error');

    if (failedAttempts >= MAX_ATTEMPTS) {
      startLockout(LOCKOUT_SECONDS);
    } else {
      errEl.textContent = 'Неверный пароль';
      input.focus();
    }

    if (currentUser) lightdm.authenticate(currentUser.username);
  };

  const passwordInput = document.getElementById('password');
  const submitBtn = document.getElementById('submit');
  const showPassBtn = document.getElementById('show-pass');

  passwordInput.addEventListener('input', () => {
    submitBtn.disabled = passwordInput.value.length === 0 || Boolean(lockoutTimer);
    if (!lockoutTimer) {
      document.getElementById('error-msg').textContent = '';
      document.getElementById('password-wrap').classList.remove('is-error');
    }
  });

  showPassBtn.addEventListener('click', () => {
    const reveal = passwordInput.type === 'password';
    passwordInput.type = reveal ? 'text' : 'password';
    document.getElementById('eye-open').hidden = reveal;
    document.getElementById('eye-closed').hidden = !reveal;
    showPassBtn.setAttribute('aria-label', reveal ? 'Скрыть пароль' : 'Показать пароль');
    passwordInput.focus();
  });

  const handleCaps = (e) => {
    if (typeof e.getModifierState === 'function') {
      document.getElementById('capslock-badge').hidden = !e.getModifierState('CapsLock');
    }
  };
  document.addEventListener('keydown', handleCaps);
  document.addEventListener('keyup', handleCaps);

  document.addEventListener('keydown', e => {
    if (!document.getElementById('confirm-backdrop').hidden) {
      if (e.key === 'Escape') closeConfirm();
      return;
    }
    if (!isLoginMode) {
      enterLoginMode();
    } else if (e.key === 'Escape') {
      const hasOpenPopup = !document.getElementById('user-menu').hidden || !document.getElementById('session-menu').hidden;
      if (hasOpenPopup) {
        closePopups();
      } else {
        exitLoginMode();
      }
    }
  });

  document.addEventListener('click', () => {
    closePopups();
    if (!isLoginMode && document.getElementById('confirm-backdrop').hidden) {
      enterLoginMode();
    }
  });

  document.getElementById('login-form').addEventListener('submit', e => {
    e.preventDefault();
    if (lockoutTimer || !passwordInput.value) return;
    submitBtn.disabled = true;
    lightdm.respond(passwordInput.value);
  });

  loadTheme();
  updateDateTime();
  setInterval(updateDateTime, 1000);
  initGreeter();
})();
