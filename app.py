from flask import Flask, render_template, request, jsonify, url_for
import threading
import re
from pathlib import Path

app = Flask(__name__)

# ---------------------------------------------------------
# 1. CONFIGURAÇÃO & ESTADO GLOBAL
# ---------------------------------------------------------
# Dicionário mestre: Código Original -> Status (Boolean)
# ATENÇÃO: Em produção multi-worker (Gunicorn), use Redis ou SQLite (ver final do arquivo).
ferramentas_esperadas = {
    "RH(49YA000779)": False,
    "TH-NH(49YA000355)": False,
    "DLI-49YA000056": False,
    "CKZ(49YA000057)": False,
    "PA(49YA000042)": False,
    "RH(49YA000209)": False,
    "040-3A-49YA000033": False,
    "KAIZEN 0.64 49YA000263": False,
    "YMRT11000298": False,
    "CN-R(49YA000049)": False,
    "ZF(49YA000064)": False,
    "CN(49YA000041)": False,
    "S-49YA000060": False,
    "C263-C264 BO021213": False
}

state_lock = threading.Lock()

# ---------------------------------------------------------
# 2. HELPERS: Sanitização & Imagens
# ---------------------------------------------------------
def sanitize_id(text: str) -> str:
    """
    Converte para ID HTML/CSS/JS seguro.
    Ex: "RH(49YA000779)" -> "RH_49YA000779_"
    Ex: "KAIZEN 0.64 49YA000263" -> "KAIZEN_0_64_49YA000263"
    """
    # Substitui sequências de não-alfanuméricos por um único underscore
    # Remove underscores no início/fim
    return re.sub(r'[^a-zA-Z0-9]+', '_', text).strip('_')


def build_imagens_dict(ferramentas_dict, static_folder: str, subpasta: str = 'img/ferramentas') -> dict:
    """
    Varre a pasta static/img/ferramentas procurando arquivos nomeados com o ID sanitizado.
    Ordem de prioridade: .webp > .jpg > .jpeg > .png > .avif
    Retorna: { "Código Original": "/static/img/ferramentas/ID_SANITIZADO.webp", ... }
    """
    base_path = Path(static_folder) / subpasta
    extensoes = ['.webp', '.jpg', '.jpeg', '.png', '.avif']
    resultado = {}

    if not base_path.is_dir():
        app.logger.warning(f"Pasta de imagens não encontrada: {base_path}")
        return {cod: "" for cod in ferramentas_dict.keys()}

    for cod in ferramentas_dict.keys():
        safe_name = sanitize_id(cod)  # Ex: "RH_49YA000779_"
        url_encontrada = ""
        
        for ext in extensoes:
            candidate = base_path / f"{safe_name}{ext}"
            if candidate.is_file():
                url_encontrada = url_for('static', filename=f'{subpasta}/{safe_name}{ext}')
                break
        
        resultado[cod] = url_encontrada
    
    return resultado


# Registra filtro no Jinja2: {{ cod | sanitize_id }}
app.jinja_env.filters['sanitize_id'] = sanitize_id


# ---------------------------------------------------------
# 3. ROTAS
# ---------------------------------------------------------
@app.route('/')
def index():
    # Gera dicionário de imagens dinamicamente olhando o disco
    imagens = build_imagens_dict(ferramentas_esperadas, app.static_folder)
    
    return render_template(
        'index.html', 
        ferramentas=ferramentas_esperadas, 
        imagens=imagens
    )


@app.route('/scan', methods=['POST'])
def scan():
    data = request.get_json(silent=True) or {}
    codigo = data.get('code', '').strip()

    response = {
        "status": "erro",
        "mensagem": "Código inválido",
        "code_received": codigo,
        "lista": {}
    }

    with state_lock:
        # 1. Existe na lista mestra?
        if codigo not in ferramentas_esperadas:
            response["mensagem"] = "Ferramenta não reconhecida"
            response["status"] = "not_found"
            response["lista"] = ferramentas_esperadas.copy()
            return jsonify(response), 404

        # 2. Já validada?
        if ferramentas_esperadas[codigo]:
            response["mensagem"] = "Ferramenta já validada"
            response["status"] = "duplicate"
            response["lista"] = ferramentas_esperadas.copy()
            return jsonify(response), 409

        # 3. Sucesso
        ferramentas_esperadas[codigo] = True
        response["status"] = "ok"
        response["mensagem"] = "Ferramenta validada com sucesso"
        response["lista"] = ferramentas_esperadas.copy()
        return jsonify(response), 200


# ---------------------------------------------------------
# 4. EXECUÇÃO
# ---------------------------------------------------------
if __name__ == '__main__':
    # Cria pasta de imagens se não existir (facilita teste inicial)
    img_dir = Path(app.static_folder) / 'img' / 'ferramentas'
    img_dir.mkdir(parents=True, exist_ok=True)
    
    app.run(debug=True, host='0.0.0.0', port=5000)


# ==============================================================
# 💡 NOTA DE PRODUÇÃO: ESTADO COMPARTILHADO (MULTI-WORKER)
# ==============================================================
# O `ferramentas_esperadas` em memória + `threading.Lock` FUNCIONA apenas para:
#   - `app.run()` (dev server, single process, multi-thread)
#   - Gunicorn com `--workers=1`
#
# SE FOR USAR GUNICORN COM MÚLTIPLOS WORKERS (ex: --workers=4):
# Cada worker terá sua cópia privada do dicionário -> Perda de dados.
#
# SOLUÇÃO RÁPIDA (SQLite + Flask-SQLAlchemy):
# ---------------------------------------------------------
# 1. pip install flask-sqlalchemy
# 2. Adicione no topo:
#    from flask_sqlalchemy import SQLAlchemy
#    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ferramentas.db'
#    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
#    db = SQLAlchemy(app)
#
# 3. Modelo:
#    class Ferramenta(db.Model):
#        id = db.Column(db.String(100), primary_key=True)
#        validada = db.Column(db.Boolean, default=False)
#
# 4. No `if __name__ == '__main__':` (ou comando `flask init-db`):
#    with app.app_context():
#        db.create_all()
#        if not Ferramenta.query.first():
#            for cod in ferramentas_esperadas: db.session.add(Ferramenta(id=cod))
#            db.session.commit()
#
# 5. Na rota `/scan`:
#    ferr = Ferramenta.query.get(codigo)
#    if not ferr: return 404
#    if ferr.validada: return 409
#    ferr.validada = True; db.session.commit()
#    return 200
# ---------------------------------------------------------
