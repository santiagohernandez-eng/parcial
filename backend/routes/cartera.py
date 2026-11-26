from flask import Blueprint, jsonify, request
from mysql.connector import Error
from config import get_db_connection

cartera_bp = Blueprint('cartera', __name__, url_prefix='/api/cartera')

def asegurar_estructura_cartera(cursor, conn):
    try:
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS recibos_caja (
            id_recibo INT AUTO_INCREMENT PRIMARY KEY,
            id_venta INT NOT NULL,
            monto_abono DECIMAL(10,2) NOT NULL DEFAULT 0.00,
            fecha_abono TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            observacion VARCHAR(255) DEFAULT NULL,
            id_usuario INT DEFAULT NULL
        ) ENGINE=InnoDB;
        """)
        conn.commit()
    except Exception:
        pass

    try:
        cursor.execute("SHOW COLUMNS FROM recibos_caja")
        cols = [c['Field'].lower() if isinstance(c, dict) else c[0].lower() for c in cursor.fetchall()]

        if 'monto_abono' not in cols:
            cursor.execute("ALTER TABLE recibos_caja ADD COLUMN monto_abono DECIMAL(10,2) NOT NULL DEFAULT 0.00")
            for c_alt in ['valor', 'monto', 'abono', 'valor_abono', 'total']:
                if c_alt in cols:
                    cursor.execute(f"UPDATE recibos_caja SET monto_abono = `{c_alt}` WHERE monto_abono = 0")
                    break
            conn.commit()

        if 'id_venta' not in cols:
            cursor.execute("ALTER TABLE recibos_caja ADD COLUMN id_venta INT DEFAULT NULL")
            for c_alt in ['ventas_id_venta', 'venta_id', 'idventa']:
                if c_alt in cols:
                    cursor.execute(f"UPDATE recibos_caja SET id_venta = `{c_alt}` WHERE id_venta IS NULL")
                    break
            conn.commit()

        if 'fecha_abono' not in cols:
            cursor.execute("ALTER TABLE recibos_caja ADD COLUMN fecha_abono TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP")
            conn.commit()

        if 'observacion' not in cols:
            cursor.execute("ALTER TABLE recibos_caja ADD COLUMN observacion VARCHAR(255) DEFAULT NULL")
            conn.commit()
    except Exception:
        pass

    try:
        cursor.execute("UPDATE ventas SET estado_venta = 'Por Pagar' WHERE estado_venta IN ('Completada', 'Pendiente') OR estado_venta IS NULL")
        conn.commit()
    except Exception:
        pass

@cartera_bp.route('/pendientes', methods=['GET'])
def listar_cuentas_por_cobrar():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        asegurar_estructura_cartera(cursor, conn)

        sql = """
        SELECT
            v.id_venta,
            v.fecha_venta,
            COALESCE(v.total_venta, 0.0) AS total_venta,
            COALESCE(v.estado_venta, 'Por Pagar') AS estado_venta,
            COALESCE(t.nombre, 'Consumidor Final') AS nombre_tercero,
            COALESCE(t.contacto, '-') AS contacto_tercero,
            COALESCE(u.nombre, u.correo, 'Sistema') AS nombre_usuario,
            COALESCE(SUM(rc.monto_abono), 0) AS total_abonado,
            (COALESCE(v.total_venta, 0.0) - COALESCE(SUM(rc.monto_abono), 0)) AS saldo_pendiente
        FROM ventas v
        LEFT JOIN terceros t ON v.id_tercero = t.id_tercero
        LEFT JOIN usuarios u ON v.id_usuario = u.id_usuario
        LEFT JOIN recibos_caja rc ON v.id_venta = rc.id_venta
        WHERE v.estado_venta != 'Anulado' OR v.estado_venta IS NULL
        GROUP BY v.id_venta, v.fecha_venta, v.total_venta, v.estado_venta, t.nombre, t.contacto, u.nombre, u.correo
        ORDER BY v.id_venta DESC;
        """
        cursor.execute(sql)
        filas = cursor.fetchall()
        for f in filas:
            f['fecha_venta'] = str(f['fecha_venta'])
            f['total_venta'] = float(f['total_venta'])
            f['total_abonado'] = float(f['total_abonado'])
            f['saldo_pendiente'] = float(f['saldo_pendiente'])
        return jsonify(filas), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@cartera_bp.route('/abonos', methods=['POST'])
def registrar_abono():
    datos = request.json
    if not datos or 'id_venta' not in datos or 'monto_abono' not in datos:
        return jsonify({"error": "Los campos 'id_venta' y 'monto_abono' son obligatorios."}), 400

    try:
        monto = float(datos['monto_abono'])
        if monto <= 0:
            return jsonify({"error": "El monto del abono debe ser mayor a cero."}), 400
    except ValueError:
        return jsonify({"error": "Monto de abono inválido."}), 400

    id_venta = int(datos['id_venta'])
    observacion = datos.get('observacion', '')
    id_usuario = datos.get('id_usuario', 1)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        asegurar_estructura_cartera(cursor, conn)

        cursor.execute("SELECT id_venta, total_venta, estado_venta FROM ventas WHERE id_venta = %s", (id_venta,))
        venta = cursor.fetchone()
        if not venta:
            return jsonify({"error": f"Venta #{id_venta} no encontrada."}), 404

        if venta.get('estado_venta') == 'Anulado':
            return jsonify({"error": "No se pueden realizar abonos a una factura Anulada."}), 400

        cursor.execute("SELECT COALESCE(SUM(monto_abono), 0) AS abonado FROM recibos_caja WHERE id_venta = %s", (id_venta,))
        abono_actual = float(cursor.fetchone()['abonado'])
        total_venta = float(venta['total_venta'] or 0.0)
        saldo = total_venta - abono_actual

        if total_venta > 0 and monto > (saldo + 0.01):
            return jsonify({"error": f"El monto (${monto:,.2f}) supera el saldo pendiente (${saldo:,.2f})."}), 400

        sql_insert = """
        INSERT INTO recibos_caja (id_venta, monto_abono, observacion, id_usuario)
        VALUES (%s, %s, %s, %s)
        """
        cursor.execute(sql_insert, (id_venta, monto, observacion, id_usuario))
        id_recibo = cursor.lastrowid

        nuevo_total_abonado = abono_actual + monto
        nuevo_estado = 'Pagado' if total_venta > 0 and nuevo_total_abonado >= (total_venta - 0.01) else 'Por Pagar'

        cursor.execute("UPDATE ventas SET estado_venta = %s WHERE id_venta = %s", (nuevo_estado, id_venta))

        conn.commit()
        return jsonify({
            "mensaje": "Abono registrado con éxito",
            "id_recibo": id_recibo,
            "nuevo_estado_factura": nuevo_estado,
            "total_abonado": nuevo_total_abonado,
            "saldo_restante": max(0.0, total_venta - nuevo_total_abonado)
        }), 201

    except Error as err:
        if conn:
            conn.rollback()
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 400
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@cartera_bp.route('/recibos/<int:id_venta>', methods=['GET'])
def obtener_recibos_venta(id_venta):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        asegurar_estructura_cartera(cursor, conn)

        sql = """
        SELECT
            rc.id_recibo,
            rc.id_venta,
            rc.monto_abono,
            rc.fecha_abono,
            rc.observacion,
            COALESCE(u.nombre, u.correo, 'Sistema') AS nombre_usuario
        FROM recibos_caja rc
        LEFT JOIN usuarios u ON rc.id_usuario = u.id_usuario
        WHERE rc.id_venta = %s
        ORDER BY rc.id_recibo ASC;
        """
        cursor.execute(sql, (id_venta,))
        recibos = cursor.fetchall()
        for r in recibos:
            r['fecha_abono'] = str(r['fecha_abono'])
            r['monto_abono'] = float(r['monto_abono'])
        return jsonify(recibos), 200
    except Error as err:
        return jsonify({"error_db": err.msg, "codigo": err.errno}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
