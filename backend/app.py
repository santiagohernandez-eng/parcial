import os
from flask import Flask, render_template, jsonify
from flask_cors import CORS
from routes.productos import productos_bp
from routes.terceros import terceros_bp
from routes.ventas import ventas_bp
from routes.pedidos import pedidos_bp
from routes.usuarios import usuarios_bp
from routes.reportes import reportes_bp
from routes.auth import auth_bp
from routes.cartera import cartera_bp

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "clave_super_secreta_erp_bd2")
CORS(app)

app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(productos_bp, url_prefix='/api/productos')
app.register_blueprint(terceros_bp, url_prefix='/api/terceros')
app.register_blueprint(ventas_bp, url_prefix='/api/ventas')
app.register_blueprint(pedidos_bp, url_prefix='/api/pedidos')
app.register_blueprint(usuarios_bp, url_prefix='/api/usuarios')
app.register_blueprint(reportes_bp, url_prefix='/api/reportes')
app.register_blueprint(cartera_bp, url_prefix='/api/cartera')

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "app": "proyecto_bd2"}), 200

if __name__ == '__main__':
    puerto = int(os.getenv("PORT", 5000))
    app.run(host='0.0.0.0', port=puerto, debug=True)
