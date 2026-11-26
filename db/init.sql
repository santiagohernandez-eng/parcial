DROP DATABASE IF EXISTS erp;
CREATE DATABASE erp DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE erp;

CREATE TABLE usuarios (
    id_usuario INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    correo VARCHAR(100) NOT NULL UNIQUE,
    contrasena VARCHAR(255) NOT NULL DEFAULT '123456',
    estado TINYINT NOT NULL DEFAULT 1
) ENGINE=InnoDB;

CREATE TABLE terceros (
    id_tercero INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    correo VARCHAR(100) NOT NULL,
    contacto VARCHAR(50) NOT NULL,
    estado TINYINT NOT NULL DEFAULT 1
) ENGINE=InnoDB;

CREATE TABLE productos (
    id_producto INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    cantidad_stock INT NOT NULL DEFAULT 0,
    nivel_minimo INT NOT NULL DEFAULT 0,
    precioCompra DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    precioVenta DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    tarifa_iva DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    estado TINYINT NOT NULL DEFAULT 1,
    imagen VARCHAR(255) DEFAULT NULL
) ENGINE=InnoDB;

CREATE TABLE ventas (
    id_venta INT AUTO_INCREMENT PRIMARY KEY,
    fecha_venta TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_venta DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    estado_venta VARCHAR(30) NOT NULL DEFAULT 'Por Pagar',
    id_usuario INT NOT NULL,
    id_tercero INT NOT NULL,
    CONSTRAINT fk_ventas_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario),
    CONSTRAINT fk_ventas_tercero FOREIGN KEY (id_tercero) REFERENCES terceros(id_tercero)
) ENGINE=InnoDB;

CREATE TABLE detalleventa (
    id_detalle_venta INT AUTO_INCREMENT PRIMARY KEY,
    id_venta INT NOT NULL,
    id_producto INT NOT NULL,
    cantidad INT NOT NULL,
    precioUnitario DECIMAL(10,2) NOT NULL,
    subtotal DECIMAL(10,2) GENERATED ALWAYS AS (cantidad * precioUnitario) STORED,
    porcentaje_iva DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_dventa_venta FOREIGN KEY (id_venta) REFERENCES ventas(id_venta) ON DELETE CASCADE,
    CONSTRAINT fk_dventa_producto FOREIGN KEY (id_producto) REFERENCES productos(id_producto)
) ENGINE=InnoDB;

CREATE TABLE recibos_caja (
    id_recibo INT AUTO_INCREMENT PRIMARY KEY,
    id_venta INT NOT NULL,
    monto_abono DECIMAL(10,2) NOT NULL,
    fecha_abono TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    observacion VARCHAR(255) DEFAULT NULL,
    id_usuario INT DEFAULT NULL,
    CONSTRAINT fk_recibo_venta FOREIGN KEY (id_venta) REFERENCES ventas(id_venta) ON DELETE RESTRICT,
    CONSTRAINT fk_recibo_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario)
) ENGINE=InnoDB;

CREATE TABLE pedidos (
    id_pedido INT AUTO_INCREMENT PRIMARY KEY,
    fecha_pedido TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_pedido DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    estado_pedido VARCHAR(30) NOT NULL DEFAULT 'Pendiente',
    id_usuario INT NOT NULL,
    id_tercero INT NOT NULL,
    CONSTRAINT fk_pedidos_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario),
    CONSTRAINT fk_pedidos_tercero FOREIGN KEY (id_tercero) REFERENCES terceros(id_tercero)
) ENGINE=InnoDB;

CREATE TABLE detallepedido (
    id_detalle_pedido INT AUTO_INCREMENT PRIMARY KEY,
    id_pedido INT NOT NULL,
    id_producto INT NOT NULL,
    cantidad INT NOT NULL,
    precioUnitario DECIMAL(10,2) NOT NULL,
    subtotal DECIMAL(10,2) GENERATED ALWAYS AS (cantidad * precioUnitario) STORED,
    CONSTRAINT fk_dpedido_pedido FOREIGN KEY (id_pedido) REFERENCES pedidos(id_pedido) ON DELETE CASCADE,
    CONSTRAINT fk_dpedido_producto FOREIGN KEY (id_producto) REFERENCES productos(id_producto)
) ENGINE=InnoDB;

DELIMITER $$
CREATE TRIGGER ventas_BEFORE_INSERT
BEFORE INSERT ON ventas
FOR EACH ROW
BEGIN
    DECLARE v_estado TINYINT;
    SELECT estado INTO v_estado
    FROM terceros
    WHERE id_tercero = NEW.id_tercero;

    IF v_estado = 0 OR v_estado IS NULL THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'No se puede crear la venta: el cliente se encuentra inactivo en el sistema (Soft Delete).';
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER pedidos_BEFORE_INSERT
BEFORE INSERT ON pedidos
FOR EACH ROW
BEGIN
    DECLARE v_estado TINYINT;
    SELECT estado INTO v_estado
    FROM terceros
    WHERE id_tercero = NEW.id_tercero;

    IF v_estado = 0 OR v_estado IS NULL THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'No se puede crear el pedido: el proveedor se encuentra inactivo en el sistema (Soft Delete).';
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER ventas_BEFORE_UPDATE
BEFORE UPDATE ON ventas
FOR EACH ROW
BEGIN
    IF OLD.estado_venta = 'Anulado' AND NEW.estado_venta = 'Anulado' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'La venta ya fue anulada anteriormente. No se puede anular dos veces.';
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER ventas_AFTER_UPDATE
AFTER UPDATE ON ventas
FOR EACH ROW
BEGIN
    IF NEW.estado_venta = 'Anulado' AND OLD.estado_venta != 'Anulado' THEN
        UPDATE productos p
        INNER JOIN detalleventa dv ON p.id_producto = dv.id_producto
        SET p.cantidad_stock = p.cantidad_stock + dv.cantidad
        WHERE dv.id_venta = NEW.id_venta;
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER detalleventa_BEFORE_INSERT
BEFORE INSERT ON detalleventa
FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    SELECT cantidad_stock INTO v_stock FROM productos WHERE id_producto = NEW.id_producto;
    IF v_stock < NEW.cantidad THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Stock insuficiente para realizar la venta';
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER detalleventa_AFTER_INSERT
AFTER INSERT ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE productos
    SET cantidad_stock = cantidad_stock - NEW.cantidad
    WHERE id_producto = NEW.id_producto;

    UPDATE ventas
    SET total_venta = total_venta + (NEW.cantidad * NEW.precioUnitario)
    WHERE id_venta = NEW.id_venta;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER detallepedido_AFTER_INSERT
AFTER INSERT ON detallepedido
FOR EACH ROW
BEGIN
    UPDATE productos
    SET cantidad_stock = cantidad_stock + NEW.cantidad
    WHERE id_producto = NEW.id_producto;

    UPDATE pedidos
    SET total_pedido = total_pedido + (NEW.cantidad * NEW.precioUnitario)
    WHERE id_pedido = NEW.id_pedido;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER recibos_caja_BEFORE_INSERT
BEFORE INSERT ON recibos_caja
FOR EACH ROW
BEGIN
    DECLARE v_estado VARCHAR(30);
    DECLARE v_total DECIMAL(10,2);
    DECLARE v_abonado DECIMAL(10,2);

    SELECT estado_venta, total_venta INTO v_estado, v_total
    FROM ventas
    WHERE id_venta = NEW.id_venta;

    IF v_estado = 'Anulado' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'No se pueden registrar abonos a una factura Anulada.';
    END IF;

    IF v_estado = 'Pagado' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Esta factura ya se encuentra totalmente Pagada.';
    END IF;

    SELECT COALESCE(SUM(monto_abono), 0) INTO v_abonado
    FROM recibos_caja
    WHERE id_venta = NEW.id_venta;

    IF (v_abonado + NEW.monto_abono) > v_total THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'El abono supera el saldo pendiente de la factura.';
    END IF;
END$$
DELIMITER ;

DELIMITER $$
CREATE TRIGGER recibos_caja_AFTER_INSERT
AFTER INSERT ON recibos_caja
FOR EACH ROW
BEGIN
    DECLARE v_total DECIMAL(10,2);
    DECLARE v_abonado DECIMAL(10,2);

    SELECT total_venta INTO v_total
    FROM ventas
    WHERE id_venta = NEW.id_venta;

    SELECT COALESCE(SUM(monto_abono), 0) INTO v_abonado
    FROM recibos_caja
    WHERE id_venta = NEW.id_venta;

    IF v_abonado >= v_total THEN
        UPDATE ventas
        SET estado_venta = 'Pagado'
        WHERE id_venta = NEW.id_venta;
    ELSE
        UPDATE ventas
        SET estado_venta = 'Por Pagar'
        WHERE id_venta = NEW.id_venta;
    END IF;
END$$
DELIMITER ;

INSERT INTO usuarios (id_usuario, nombre, correo, contrasena, estado) VALUES
(1, 'Administrador', 'admin@empresa.com', '123456', 1),
(2, 'Vendedor Principal', 'ventas@empresa.com', '123456', 1);

INSERT INTO terceros (id_tercero, nombre, correo, contacto, estado) VALUES
(1, 'TecnoGlobal S.A.S', 'contacto@tecnoglobal.com', '3104567890', 1),
(2, 'Distribuidora del Norte', 'ventas@delnorte.com', '3001234567', 1),
(3, 'Carlos Rodriguez (Cliente)', 'carlos.r@gmail.com', '3157894561', 1),
(4, 'Ana María Torres (Cliente)', 'ana.torres@gmail.com', '3129876543', 1);

INSERT INTO productos (id_producto, nombre, cantidad_stock, nivel_minimo, precioCompra, precioVenta, tarifa_iva, estado) VALUES
(1, 'Teclado Mecánico RGB', 25, 5, 80000.00, 135000.00, 19.00, 1),
(2, 'Mouse Inalámbrico Ergonómico', 40, 8, 45000.00, 75000.00, 19.00, 1),
(3, 'Monitor Gamer 24" 144Hz', 15, 3, 420000.00, 680000.00, 19.00, 1),
(4, 'Memoria RAM DDR4 16GB', 30, 6, 120000.00, 190000.00, 19.00, 1),
(5, 'Disco SSD NVMe 1TB', 20, 4, 180000.00, 290000.00, 19.00, 1);
