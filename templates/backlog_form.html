{% extends "base.html" %}
{% block content %}
<div class="container">
  <h2>{% if mode=='new' %}Νέο Backlog Item{% else %}Επεξεργασία Backlog Item{% endif %}</h2>

  <div class="card" style="margin-top:12px;">
    <div class="card-body">
      <form method="post">
        <div class="mb-3">
          <label class="form-label">Τίτλος</label>
          <input class="form-control" name="title" value="{{ item['title'] if item else '' }}" required>
        </div>

        <div class="mb-3">
          <label class="form-label">Περιγραφή</label>
          <textarea class="form-control" name="description" rows="4">{{ item['description'] if item else '' }}</textarea>
        </div>

        <div class="row" style="display:flex; gap:10px; flex-wrap:wrap;">
          <div style="min-width:220px; flex:1;">
            <label class="form-label">Status</label>
            {% set cur = item['status'] if item else 'Planned' %}
            <select class="form-control" name="status">
              {% for s in ['Planned','In Progress','Done','Blocked'] %}
                <option value="{{s}}" {% if cur==s %}selected{% endif %}>{{ s }}</option>
              {% endfor %}
            </select>
          </div>
          <div style="min-width:220px; flex:1;">
            <label class="form-label">Priority</label>
            {% set curp = item['priority'] if item else 'Medium' %}
            <select class="form-control" name="priority">
              {% for p in ['Low','Medium','High','Critical'] %}
                <option value="{{p}}" {% if curp==p %}selected{% endif %}>{{ p }}</option>
              {% endfor %}
            </select>
          </div>
          <div style="min-width:220px; flex:1;">
            <label class="form-label">Target Version</label>
            <input class="form-control" name="target_version" value="{{ item['target_version'] if item else '' }}" placeholder="π.χ. 1.1.0">
          </div>
        </div>

        <div style="margin-top:16px; display:flex; gap:10px;">
          <button class="btn btn-primary" type="submit">Αποθήκευση</button>
          <a class="btn btn-secondary" href="{{ url_for('backlog.backlog_list') }}">Πίσω</a>
        </div>
      </form>
    </div>
  </div>
</div>
{% endblock %}
