<!doctype html>
<html lang="el">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Password - BIROS ERP</title>
  <link rel="icon" href="/favicon.ico">
  <style>
    :root{
      --bg:#f5f7fb;
      --panel:#ffffff;
      --text:#111827;
      --muted:#6b7280;
      --border:#e5e7eb;
      --primary:#2563eb;
      --shadow: 0 8px 24px rgba(17,24,39,.08);
      --radius: 14px;
    }
    *{box-sizing:border-box}
    body{
      margin:0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial;
      background:var(--bg);
      color:var(--text);
      display:flex;
      min-height:100vh;
      align-items:center;
      justify-content:center;
      padding:18px;
    }
    .card{
      width: min(520px, 100%);
      background:var(--panel);
      border:1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      padding:18px;
    }
    .brand{display:flex; align-items:center; gap:12px; margin-bottom:10px;}
    .logo{
      width:44px; height:44px; border-radius:14px;
      box-shadow: var(--shadow);
      overflow:hidden;
      display:grid; place-items:center;
      background:#fff;
      border:1px solid var(--border);
      flex:0 0 auto;
    }
    .logo img{width:38px; height:38px; display:block;}
    h1{margin:0; font-size:18px;}
    p{margin:4px 0 0 0; color:var(--muted); font-size:13px;}
    .flash{margin:12px 0 0 0;}
    .flash-item{
      border-radius:12px;
      padding:10px 12px;
      border:1px solid var(--border);
      margin-bottom:10px;
      font-size:13px;
    }
    .flash-item.success{background:#ecfdf5; border-color:#a7f3d0; color:#065f46;}
    .flash-item.error{background:#fef2f2; border-color:#fecaca; color:#991b1b;}
    label{display:block; font-size:12px; color:var(--muted); margin:12px 0 6px 2px;}
    input{
      width:100%;
      padding:10px 12px;
      border-radius:12px;
      border:1px solid var(--border);
      background:#fff;
      font-size:13px;
      outline:none;
    }
    input:focus{border-color:#bfdbfe; box-shadow:0 0 0 4px #eff6ff;}
    .actions{display:flex; gap:10px; flex-wrap:wrap; margin-top:14px;}
    .btn{
      display:inline-block;
      padding:10px 12px;
      border-radius:12px;
      background: var(--primary);
      color:#fff;
      border:0;
      cursor:pointer;
      font-size:13px;
      width:100%;
    }
    .btn.secondary{
      background:#fff;
      color:var(--text);
      border:1px solid var(--border);
    }
    .btn.secondary:hover{filter:brightness(.99);}
    .help{margin-top:10px; color:var(--muted); font-size:12px;}
    .row-actions{display:flex; gap:10px; margin-top:14px;}
    .row-actions .btn{width:auto; flex:1;}
    .input-wrap{ position:relative; }
    .input-wrap input{ padding-right:54px; }
    .toggle-pass{
      position:absolute;
      right:10px;
      top:50%;
      transform:translateY(-50%);
      width:36px;
      height:36px;
      border:1px solid var(--border);
      background:#fff;
      border-radius:10px;
      cursor:pointer;
      display:flex;
      align-items:center;
      justify-content:center;
      user-select:none;
    }
    .toggle-pass:hover{ filter:brightness(0.98); }
    .toggle-pass:active{ transform:translateY(-50%) scale(0.98); }
    .toggle-pass:focus{ outline:none; box-shadow:none; }
</style>
</head>
<body>
  <div class="card">
    <div class="brand">
      <div class="logo" aria-hidden="true"><img src="/static/logo.svg" alt=""></div>
      <div>
        <h1>BIROS ERP</h1>
        <p>Κωδικός (βήμα 2/3)</p>
      </div>
    </div>

    <p style="margin-top:0;color:var(--muted);font-size:13px">Χρήστης: <b>{{ username }}</b></p>

    {% with messages = get_flashed_messages(with_categories=true) %}
      {% if messages %}
        <div class="flash">
          {% for category, message in messages %}
            <div class="flash-item {{ category }}">{{ message }}</div>
          {% endfor %}
        </div>
      {% endif %}
    {% endwith %}

    <form action="/login/password" method="post" autocomplete="on">
      <input type="hidden" name="next" value="{{ next }}">

      <label for="password">Password</label>
      <div class="input-wrap">
        <input id="password" name="password" type="password" autocomplete="current-password" required autofocus>
        <button class="toggle-pass" type="button" id="toggle-pass" aria-label="Εμφάνιση/Απόκρυψη κωδικού" tabindex="-1">👁</button>
      </div>

      <div style="margin-top:10px">
        <label style="display:flex;align-items:center;gap:10px;margin:0;font-size:13px;color:var(--muted)">
          <input type="checkbox" name="remember" style="width:auto;margin:0" />
          <span>Remember me</span>
        </label>
      </div>

      <div class="row-actions">
        <a class="btn secondary" href="/login">Πίσω</a>
        <button class="btn" type="submit">Είσοδος</button>
      </div>
    </form>

  </div>

  <script>
    (function(){
      const passEl = document.getElementById('password');
      const btn = document.getElementById('toggle-pass');
      if(btn && passEl){
        btn.addEventListener('click', function(){
          const isPass = passEl.getAttribute('type') === 'password';
          passEl.setAttribute('type', isPass ? 'text' : 'password');
          btn.textContent = isPass ? '🙈' : '👁';
        });
      }
    })();
  </script>
</body>
</html>
