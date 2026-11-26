from functools import wraps
from flask import Blueprint, jsonify, request, g, current_app, session
from werkzeug.security import check_password_hash
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from mysql.connector import Error
from config import get_db_connection

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

def verificar_credenciales(contrasena_plana, contrasena_guardada):
    if not contrasena_guardada:
        return False
    if contrasena_plana == contrasena_guardada:
        return True
    try:
        return check_password_hash(contrasena_guardada, contrasena_plana)
    except Exception:
        return False

def login_requerido(f):
    @wraps(f)
    def decorada(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
        elif request.headers.get('token'):
            token = request.headers.get('token')
        elif request.args.get('token'):
            token = request.args.get('token')
        elif session.get('token'):
            token = session.get('token')

        if not token:
            return jsonify({"error": "Acceso no autorizado. Se requiere iniciar sesión."}), 401

        try:
            secret = current_app.config.get('SECRET_KEY', 'clave_super_secreta_erp_bd2')
            serializer = URLSafeTimedSerializer(secret)
            datos_usuario = serializer.loads(token, max_age=86400)
            g.usuario_actual = datos_usuario
        except SignatureExpired:
            return jsonify({"error": "La sesión ha expirado. Por favor inicie sesión nuevamente."}), 401
        except (BadSignature, Exception):
            return jsonify({"error": "Token de autenticación inválido o corrupto."}), 401

        return f(*args, **kwargs)
    return decorada

@auth_bp.route('/login', methods=['POST'])
def login():
    datos = request.json
    if not datos or 'correo' not in datos or 'contrasena' not in datos:
        return jsonify({"error": "Los campos 'correo' y 'contrasena' son obligatorios."}), 400

    correo = datos['correo'].strip()
    contrasena = str(datos['contrasena'])

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        try:
            sql = "SELECT id_usuario, nombre, correo, contrasena, estado FROM usuarios WHERE correo = %s AND estado = 1"
            cursor.execute(sql, (correo,))
            usuario = cursor.fetchone()
        except Error as err:
            if "Unknown column 'contrasena'" in str(err) or err.errno == 1054:
                cursor.execute("ALTER TABLE usuarios ADD COLUMN contrasena VARCHAR(255) NOT NULL DEFAULT '123456'")
                conn.commit()
                cursor.execute("SELECT id_usuario, nombre, correo, contrasena, estado FROM usuarios WHERE correo = %s AND estado = 1", (correo,))
                usuario = cursor.fetchone()
            else:
                raise err

        if not usuario:
            return jsonify({"error": "Usuario no encontrado o inactivo."}), 401

        if not verificar_credenciales(contrasena, usuario.get('contrasena')):
            return jsonify({"error": "Contraseña incorrecta."}), 401

        secret = current_app.config.get('SECRET_KEY', 'clave_super_secreta_erp_bd2')
        serializer = URLSafeTimedSerializer(secret)
        payload = {
            'id_usuario': usuario['id_usuario'],
            'nombre': usuario['nombre'],
            'correo': usuario['correo']
        }
        token = serializer.dumps(payload)
        session['token'] = token

        return jsonify({
            "mensaje": "Inicio de sesión exitoso",
            "token": token,
            "usuario": {
                "id_usuario": usuario['id_usuario'],
                "nombre": usuario['nombre'],
                "correo": usuario['correo']
            }
        }), 200

    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": "Error interno del servidor"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@auth_bp.route('/perfil', methods=['GET'])
@login_requerido
def perfil():
    return jsonify({
        "usuario": g.usuario_actual,
        "autenticado": True
    }), 200

@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.pop('token', None)
    return jsonify({"mensaje": "Sesión cerrada correctamente"}), 200
