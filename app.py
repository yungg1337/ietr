import os
import json
import re
import zipfile
import io
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file
import xml.etree.ElementTree as ET

app = Flask(__name__)
app.secret_key = os.urandom(24).hex()

DATA_DIR = 'data'
os.makedirs(DATA_DIR, exist_ok=True)

MODULES_FILE = os.path.join(DATA_DIR, 'modules.json')
PUBLICATIONS_FILE = os.path.join(DATA_DIR, 'publications.json')
CIR_FILE = os.path.join(DATA_DIR, 'cir.json')
FRAGMENTS_FILE = os.path.join(DATA_DIR, 'fragments.json')

def init_data_files():
    if not os.path.exists(MODULES_FILE):
        with open(MODULES_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=2)
    if not os.path.exists(PUBLICATIONS_FILE):
        with open(PUBLICATIONS_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=2)
    if not os.path.exists(CIR_FILE):
        with open(CIR_FILE, 'w', encoding='utf-8') as f:
            json.dump({}, f, ensure_ascii=False, indent=2)
    if not os.path.exists(FRAGMENTS_FILE):
        with open(FRAGMENTS_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=2)

init_data_files()

def read_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def write_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ----- Модули данных (CRUD) -----
def get_all_modules():
    return read_json(MODULES_FILE)

def get_module_by_id(mod_id):
    modules = read_json(MODULES_FILE)
    for m in modules:
        if m['id'] == mod_id:
            return m
    return None

def save_module(module_data):
    modules = read_json(MODULES_FILE)
    if 'id' in module_data and module_data['id'] is not None:
        for i, m in enumerate(modules):
            if m['id'] == module_data['id']:
                module_data['updated_at'] = datetime.now().isoformat()
                modules[i] = module_data
                break
    else:
        module_data['id'] = max([m['id'] for m in modules], default=0) + 1
        module_data['created_at'] = datetime.now().isoformat()
        module_data['updated_at'] = datetime.now().isoformat()
        modules.append(module_data)
    write_json(MODULES_FILE, modules)
    return module_data['id']

def delete_module(mod_id):
    modules = read_json(MODULES_FILE)
    modules = [m for m in modules if m['id'] != mod_id]
    write_json(MODULES_FILE, modules)

# ----- Публикации -----
def get_all_publications():
    return read_json(PUBLICATIONS_FILE)

def create_publication(name, description, dmc_list):
    pubs = read_json(PUBLICATIONS_FILE)
    new_id = max([p['id'] for p in pubs], default=0) + 1
    pubs.append({
        'id': new_id,
        'name': name,
        'description': description,
        'dmc_list': dmc_list,
        'created_at': datetime.now().isoformat()
    })
    write_json(PUBLICATIONS_FILE, pubs)

def get_publication(pub_id):
    pubs = read_json(PUBLICATIONS_FILE)
    for p in pubs:
        if p['id'] == pub_id:
            return p
    return None

# ----- CIR (глобальные репозитории) -----
def get_cir_items(cir_type):
    cir = read_json(CIR_FILE)
    return cir.get(cir_type, [])

def add_cir_item(cir_type, code, data):
    cir = read_json(CIR_FILE)
    if cir_type not in cir:
        cir[cir_type] = []
    # обновить или добавить
    for i, item in enumerate(cir[cir_type]):
        if item['code'] == code:
            cir[cir_type][i]['data'] = data
            break
    else:
        cir[cir_type].append({'code': code, 'data': data})
    write_json(CIR_FILE, cir)

# ----- Фрагменты -----
def get_fragments():
    return read_json(FRAGMENTS_FILE)

def add_fragment(name, content):
    frags = read_json(FRAGMENTS_FILE)
    frags.append({'id': len(frags)+1, 'name': name, 'content': content, 'created_at': datetime.now().isoformat()})
    write_json(FRAGMENTS_FILE, frags)

# ----- Пользователи (users.txt) -----
USERS_FILE = 'users.txt'

def init_users_file():
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            f.write("admin;admin;Администратор;admin\n")
            f.write("author;author;Автор МД;author\n")
            f.write("publisher;publisher;Ответственный за публикацию;publisher\n")
            f.write("controller;controller;Нормоконтролёр;controller\n")

def get_all_users():
    users = []
    if not os.path.exists(USERS_FILE):
        init_users_file()
    with open(USERS_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                parts = line.split(';')
                if len(parts) >= 4:
                    users.append({
                        'login': parts[0],
                        'password': parts[1],
                        'name': parts[2],
                        'role': parts[3]
                    })
    return users

def check_user(login, password):
    for u in get_all_users():
        if u['login'] == login and u['password'] == password:
            return u
    return None

def add_user(login, password, name, role):
    if any(u['login'] == login for u in get_all_users()):
        return False
    with open(USERS_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{login};{password};{name};{role}\n")
    return True

def delete_user(login):
    users = get_all_users()
    users = [u for u in users if u['login'] != login]
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        for u in users:
            f.write(f"{u['login']};{u['password']};{u['name']};{u['role']}\n")

def update_user(login, new_name, new_role):
    users = get_all_users()
    for u in users:
        if u['login'] == login:
            u['name'] = new_name
            u['role'] = new_role
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        for u in users:
            f.write(f"{u['login']};{u['password']};{u['name']};{u['role']}\n")

# ----- Декораторы -----
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def role_required(allowed):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user' not in session or session['user']['role'] not in allowed:
                return jsonify({'error': 'Недостаточно прав'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

# ----- Валидация XML (упрощённая по ГОСТ 2.621) -----
def validate_module_xml(xml_str, module_type):
    try:
        root = ET.fromstring(xml_str)
        if module_type != 'brex' and root.tag != 'dataModule':
            return False, "Корневой элемент должен быть dataModule"
        if module_type != 'brex' and root.find('identAndStatusSection') is None:
            return False, "Отсутствует identAndStatusSection"
        return True, ""
    except Exception as e:
        return False, str(e)

# ----- Генерация DMC (пример для конструктора) -----
def build_dmc(model_ident, system_code, info_code):
    return f"{model_ident}-{system_code}-{info_code}"

# ----- Маршруты -----
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login = request.form['login']
        pwd = request.form['password']
        user = check_user(login, pwd)
        if user:
            session['user'] = user
            return redirect(url_for('modules_list'))
        return render_template('login.html', error='Неверный логин или пароль')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        login = request.form['login']
        pwd = request.form['password']
        name = request.form['name']
        role = request.form['role']
        if add_user(login, pwd, name, role):
            return redirect(url_for('login'))
        return render_template('register.html', error='Пользователь уже существует')
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('index'))

# ----- Реестр модулей (DMRL) -----
@app.route('/modules')
@login_required
def modules_list():
    modules = get_all_modules()
    return render_template('modules.html', user=session['user'], modules=modules)

@app.route('/module/create', methods=['GET'])
@login_required
@role_required(['author', 'publisher', 'admin'])
def module_create_form():
    return render_template('module_edit.html', user=session['user'], module=None, types=['descript', 'proced', 'ipd', 'fault', 'brex'])

@app.route('/module/<int:mod_id>', methods=['GET'])
@login_required
def module_edit_form(mod_id):
    module = get_module_by_id(mod_id)
    if not module:
        return redirect(url_for('modules_list'))
    return render_template('module_edit.html', user=session['user'], module=module, types=['descript', 'proced', 'ipd', 'fault', 'brex'])

@app.route('/api/module/save', methods=['POST'])
@login_required
@role_required(['author', 'publisher', 'admin'])
def api_save_module():
    data = request.json
    mod_id = data.get('id')
    dmc = data.get('dmc')
    mod_type = data.get('type')
    title = data.get('title')
    status = data.get('status', 'draft')
    version = data.get('version', '1.0')
    applicability = data.get('applicability', '')

    # Генерация XML на основе типа и полей формы
    if mod_type == 'descript':
        description = data.get('description', '')
        content_xml = f'''<dataModule>
    <identAndStatusSection>
        <dataModuleCode>{dmc}</dataModuleCode>
        <title>{title}</title>
        <status>{status}</status>
        <version>{version}</version>
    </identAndStatusSection>
    <contentSection>
        <description>{description}</description>
    </contentSection>
</dataModule>'''
    elif mod_type == 'proced':
        steps = data.get('steps', [])
        steps_xml = ''.join([f'<step>{s}</step>' for s in steps])
        content_xml = f'''<dataModule>
    <identAndStatusSection>
        <dataModuleCode>{dmc}</dataModuleCode>
        <title>{title}</title>
        <status>{status}</status>
        <version>{version}</version>
    </identAndStatusSection>
    <contentSection>
        <procedure>{steps_xml}</procedure>
    </contentSection>
</dataModule>'''
    elif mod_type == 'ipd':
        fig_href = data.get('fig_href', '')
        parts = data.get('parts', [])
        parts_xml = ''.join([f'<part id="{p["id"]}" name="{p["name"]}"/>' for p in parts])
        content_xml = f'''<dataModule>
    <identAndStatusSection>
        <dataModuleCode>{dmc}</dataModuleCode>
        <title>{title}</title>
        <status>{status}</status>
        <version>{version}</version>
    </identAndStatusSection>
    <contentSection>
        <ipd><figure href="{fig_href}"/><parts>{parts_xml}</parts></ipd>
    </contentSection>
</dataModule>'''
    else:
        content_xml = data.get('content_xml', f'<dataModule><identAndStatusSection><dataModuleCode>{dmc}</dataModuleCode><title>{title}</title></identAndStatusSection></dataModule>')

    valid, err = validate_module_xml(content_xml, mod_type)
    if not valid:
        return jsonify({'success': False, 'error': err})

    module_data = {
        'id': mod_id,
        'dmc': dmc,
        'type': mod_type,
        'title': title,
        'status': status,
        'version': version,
        'content': content_xml,
        'applicability': applicability
    }
    new_id = save_module(module_data)
    return jsonify({'success': True, 'id': new_id})

@app.route('/api/module/delete/<int:mod_id>', methods=['DELETE'])
@login_required
@role_required(['publisher', 'admin'])
def api_delete_module(mod_id):
    delete_module(mod_id)
    return jsonify({'success': True})

# ----- Публикации (сборки) -----
@app.route('/publications')
@login_required
def publications_list():
    pubs = get_all_publications()
    return render_template('publications.html', user=session['user'], publications=pubs)

@app.route('/api/publication/create', methods=['POST'])
@login_required
@role_required(['publisher', 'admin'])
def api_create_publication():
    data = request.json
    create_publication(data['name'], data.get('description', ''), data.get('dmc_list', []))
    return jsonify({'success': True})

# ----- CIR (общие репозитории) -----
@app.route('/cir/<cir_type>')
@login_required
def cir_view(cir_type):
    items = get_cir_items(cir_type)
    return render_template('cir.html', user=session['user'], cir_type=cir_type, items=items)

@app.route('/api/cir/add', methods=['POST'])
@login_required
@role_required(['publisher', 'admin'])
def api_add_cir():
    data = request.json
    add_cir_item(data['type'], data['code'], data['data'])
    return jsonify({'success': True})

# ----- Админ-панель: управление пользователями -----
@app.route('/admin/users')
@login_required
@role_required(['admin'])
def admin_users():
    users = get_all_users()
    return render_template('admin_users.html', user=session['user'], users=users)

@app.route('/api/admin/delete_user', methods=['POST'])
@login_required
@role_required(['admin'])
def api_delete_user():
    data = request.json
    delete_user(data['login'])
    return jsonify({'success': True})

@app.route('/api/admin/update_user', methods=['POST'])
@login_required
@role_required(['admin'])
def api_update_user():
    data = request.json
    update_user(data['login'], data['name'], data['role'])
    return jsonify({'success': True})

# ----- Экспорт/импорт ZIP -----
@app.route('/api/export_zip', methods=['GET'])
@login_required
@role_required(['publisher', 'admin'])
def export_zip():
    modules = get_all_modules()
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for m in modules:
            zf.writestr(f"Modules/{m['dmc']}.xml", m['content'])
        dmrl_xml = f"<DMRL><product>Система</product><modules>{''.join([f'<module dmc=\"{m['dmc']}\" type=\"{m['type']}\"/>' for m in modules])}</modules></DMRL>"
        zf.writestr("DMRL.xml", dmrl_xml)
    zip_buffer.seek(0)
    return send_file(zip_buffer, as_attachment=True, download_name="ietr_export.zip", mimetype='application/zip')

@app.route('/api/import_zip', methods=['POST'])
@login_required
@role_required(['publisher', 'admin'])
def import_zip():
    file = request.files.get('file')
    if not file:
        return jsonify({'success': False, 'error': 'Файл не выбран'})
    try:
        with zipfile.ZipFile(file, 'r') as zf:
            imported = []
            for name in zf.namelist():
                if name.startswith('Modules/') and name.endswith('.xml'):
                    content = zf.read(name).decode('utf-8')
                    dmc = name.split('/')[-1].replace('.xml', '')
                    imported.append({
                        'dmc': dmc,
                        'type': 'descript',  # упрощённо, можно анализировать XML
                        'title': f'Импорт {dmc}',
                        'content': content
                    })
            # Сохраняем импортированные модули
            modules = get_all_modules()
            for imp in imported:
                new_id = max([m['id'] for m in modules], default=0) + 1
                modules.append({
                    'id': new_id,
                    'dmc': imp['dmc'],
                    'type': imp['type'],
                    'title': imp['title'],
                    'status': 'draft',
                    'version': '1.0',
                    'content': imp['content'],
                    'applicability': '',
                    'created_at': datetime.now().isoformat(),
                    'updated_at': datetime.now().isoformat()
                })
            write_json(MODULES_FILE, modules)
        return jsonify({'success': True, 'message': f'Импортировано {len(imported)} модулей'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

if __name__ == '__main__':
    init_users_file()
    app.run(debug=True, host='127.0.0.1', port=5000)