from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

ferramentas_esperadas = {
    "ABC123": False,
    "XYZ789": False,
    "TOOL456": False
}

@app.route('/')
def index():
    return render_template('index.html', ferramentas=ferramentas_esperadas)

@app.route('/scan', methods=['POST'])
def scan():
    codigo = request.json.get('code')

    if codigo not in ferramentas_esperadas:
        return jsonify({
            "status": "erro",
            "mensagem": "Ferramenta não reconhecida",
            "lista": ferramentas_esperadas
        })

    if ferramentas_esperadas[codigo]:
        return jsonify({
            "status": "erro",
            "mensagem": "Ferramenta já validada",
            "lista": ferramentas_esperadas
        })

    ferramentas_esperadas[codigo] = True

    return jsonify({
        "status": "ok",
        "mensagem": "Ferramenta validada",
        "lista": ferramentas_esperadas
    })

if __name__ == '__main__':
    app.run(debug=True)