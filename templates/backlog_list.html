{% extends "base.html" %}
{% block content %}
<div class="container">
  <h2>Roadmap / Backlog</h2>

  <div class="card" style="margin: 12px 0;">
    <div class="card-body">
      <form method="get" class="row" style="display:flex; gap:10px; flex-wrap:wrap; align-items:end;">
        <div>
          <label class="form-label">Αναζήτηση</label>
          <input class="form-control" name="q" value="{{ q }}" placeholder="τίτλος ή περιγραφή">
        </div>
        <div>
          <label class="form-label">Status</label>
          <select class="form-control" name="status">
            <option value="" {% if not status %}selected{% endif %}>Όλα</option>
            {% for s in ['Planned','In Progress','Done','Blocked'] %}
              <option value="{{s}}" {% if status==s %}selected{% endif %}>{{ s }}</option>
            {% endfor %}
          </select>
        </div>
        <div>
          <label class="form-label">Priority</label>
          <select class="form-control" name="priority">
            <option value="" {% if not priority %}selected{% endif %}>Όλα</option>
            {% for p in ['Low','Medium','High','Critical'] %}
              <option value="{{p}}" {% if priority==p %}selected{% endif %}>{{ p }}</option>
            {% endfor %}
          </select>
        </div>
        <div>
          <button class="btn btn-primary" type="submit">Φίλτρο</button>
          <a class="btn btn-success" href="{{ url_for('backlog.backlog_new') }}">+ Νέο</a>
        </div>
      </form>
    </div>
  </div>

  <div class="card">
    <div class="card-body" style="overflow-x:auto;">
      <table class="table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Τίτλος</th>
            <th>Status</th>
            <th>Priority</th>
            <th>Target Version</th>
            <th>Updated</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {% for r in rows %}
          <tr>
            <td>{{ r['id'] }}</td>
            <td style="min-width:260px;">
              <div style="font-weight:600;">{{ r['title'] }}</div>
              {% if r['description'] %}
                <div style="opacity:.8; font-size:.95em; white-space:normal;">{{ r['description'] }}</div>
              {% endif %}
            </td>
            <td>{{ r['status'] }}</td>
            <td>{{ r['priority'] }}</td>
            <td>{{ r['target_version'] }}</td>
            <td>{{ r['updated_at'] }}</td>
            <td style="white-space:nowrap;">
              <a class="btn btn-sm btn-outline-primary" href="{{ url_for('backlog.backlog_edit', item_id=r['id']) }}">Edit</a>
              <form method="post" action="{{ url_for('backlog.backlog_delete', item_id=r['id']) }}" style="display:inline;" onsubmit="return confirm('Διαγραφή;');">
                <button class="btn btn-sm btn-outline-danger" type="submit">Delete</button>
              </form>
            </td>
          </tr>
          {% else %}
          <tr><td colspan="7" style="opacity:.8;">Δεν υπάρχουν items.</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
</div>
{% endblock %}
