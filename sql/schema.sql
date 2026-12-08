-- Esquema de la base de datos GIM (PostgreSQL).
-- Generado automáticamente desde los modelos SQLAlchemy con:
--   python -m app.export_schema
-- No editar a mano: regenerar cuando cambien los modelos.

CREATE TABLE bodegas (
	id SERIAL NOT NULL, 
	nombre VARCHAR(80) NOT NULL, 
	ubicacion VARCHAR(160), 
	activo BOOLEAN DEFAULT true NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

CREATE TABLE categorias (
	id SERIAL NOT NULL, 
	nombre VARCHAR(80) NOT NULL, 
	activo BOOLEAN DEFAULT true NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

CREATE TABLE proveedores (
	id SERIAL NOT NULL, 
	nombre VARCHAR(120) NOT NULL, 
	nit VARCHAR(30) NOT NULL, 
	contacto VARCHAR(120), 
	telefono VARCHAR(30), 
	correo VARCHAR(160), 
	activo BOOLEAN DEFAULT true NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nit)
);

CREATE TABLE unidades (
	id SERIAL NOT NULL, 
	nombre VARCHAR(80) NOT NULL, 
	abreviatura VARCHAR(10) NOT NULL, 
	activo BOOLEAN DEFAULT true NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

CREATE TABLE usuarios (
	id SERIAL NOT NULL, 
	nombre VARCHAR(120) NOT NULL, 
	correo VARCHAR(160) NOT NULL, 
	clave_hash VARCHAR(120) NOT NULL, 
	rol VARCHAR(20) NOT NULL, 
	activo BOOLEAN DEFAULT true NOT NULL, 
	intentos_fallidos INTEGER DEFAULT 0 NOT NULL, 
	bloqueado_hasta TIMESTAMP WITHOUT TIME ZONE, 
	creado_en TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (correo)
);

CREATE TABLE auditoria (
	id SERIAL NOT NULL, 
	usuario_id INTEGER, 
	accion VARCHAR(40) NOT NULL, 
	detalle VARCHAR(500) NOT NULL, 
	fecha TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id)
);

CREATE INDEX ix_auditoria_fecha ON auditoria (fecha);

CREATE INDEX ix_auditoria_usuario_id ON auditoria (usuario_id);

CREATE TABLE conteos (
	id SERIAL NOT NULL, 
	bodega_id INTEGER NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	fecha TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	estado VARCHAR(15) DEFAULT 'pendiente' NOT NULL, 
	aprobado_por INTEGER, 
	aprobado_en TIMESTAMP WITHOUT TIME ZONE, 
	motivo_ajuste VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(bodega_id) REFERENCES bodegas (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id), 
	FOREIGN KEY(aprobado_por) REFERENCES usuarios (id)
);

CREATE INDEX ix_conteos_aprobado_por ON conteos (aprobado_por);

CREATE INDEX ix_conteos_bodega_id ON conteos (bodega_id);

CREATE INDEX ix_conteos_usuario_id ON conteos (usuario_id);

CREATE TABLE entradas (
	id SERIAL NOT NULL, 
	proveedor_id INTEGER NOT NULL, 
	bodega_id INTEGER NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	fecha TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	documento VARCHAR(60), 
	estado VARCHAR(15) DEFAULT 'borrador' NOT NULL, 
	total NUMERIC(14, 2) DEFAULT 0 NOT NULL, 
	motivo_anulacion VARCHAR(255), 
	anulada_por INTEGER, 
	anulada_en TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(proveedor_id) REFERENCES proveedores (id), 
	FOREIGN KEY(bodega_id) REFERENCES bodegas (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id), 
	FOREIGN KEY(anulada_por) REFERENCES usuarios (id)
);

CREATE INDEX ix_entradas_anulada_por ON entradas (anulada_por);

CREATE INDEX ix_entradas_bodega_id ON entradas (bodega_id);

CREATE INDEX ix_entradas_proveedor_id ON entradas (proveedor_id);

CREATE INDEX ix_entradas_usuario_id ON entradas (usuario_id);

CREATE TABLE productos (
	id SERIAL NOT NULL, 
	sku VARCHAR(40) NOT NULL, 
	nombre VARCHAR(120) NOT NULL, 
	descripcion VARCHAR(255), 
	categoria_id INTEGER NOT NULL, 
	unidad_id INTEGER NOT NULL, 
	costo_promedio NUMERIC(14, 4) DEFAULT 0 NOT NULL, 
	precio_venta NUMERIC(14, 2) DEFAULT 0 NOT NULL, 
	stock_minimo NUMERIC(14, 3) DEFAULT 0 NOT NULL, 
	activo BOOLEAN DEFAULT true NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (sku), 
	FOREIGN KEY(categoria_id) REFERENCES categorias (id), 
	FOREIGN KEY(unidad_id) REFERENCES unidades (id)
);

CREATE INDEX ix_productos_categoria_id ON productos (categoria_id);

CREATE INDEX ix_productos_unidad_id ON productos (unidad_id);

CREATE TABLE salidas (
	id SERIAL NOT NULL, 
	bodega_id INTEGER NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	fecha TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	motivo VARCHAR(25) NOT NULL, 
	documento VARCHAR(60), 
	estado VARCHAR(15) DEFAULT 'confirmada' NOT NULL, 
	total NUMERIC(14, 2) DEFAULT 0 NOT NULL, 
	motivo_anulacion VARCHAR(255), 
	anulada_por INTEGER, 
	anulada_en TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(bodega_id) REFERENCES bodegas (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id), 
	FOREIGN KEY(anulada_por) REFERENCES usuarios (id)
);

CREATE INDEX ix_salidas_anulada_por ON salidas (anulada_por);

CREATE INDEX ix_salidas_bodega_id ON salidas (bodega_id);

CREATE INDEX ix_salidas_usuario_id ON salidas (usuario_id);

CREATE TABLE conteo_detalle (
	id SERIAL NOT NULL, 
	conteo_id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	cantidad_sistema NUMERIC(14, 3) NOT NULL, 
	cantidad_contada NUMERIC(14, 3) NOT NULL, 
	diferencia NUMERIC(14, 3) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conteo_id) REFERENCES conteos (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id)
);

CREATE INDEX ix_conteo_detalle_conteo_id ON conteo_detalle (conteo_id);

CREATE INDEX ix_conteo_detalle_producto_id ON conteo_detalle (producto_id);

CREATE TABLE entrada_detalle (
	id SERIAL NOT NULL, 
	entrada_id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	cantidad NUMERIC(14, 3) NOT NULL, 
	costo_unitario NUMERIC(14, 4) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(entrada_id) REFERENCES entradas (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id)
);

CREATE INDEX ix_entrada_detalle_entrada_id ON entrada_detalle (entrada_id);

CREATE INDEX ix_entrada_detalle_producto_id ON entrada_detalle (producto_id);

CREATE TABLE existencias (
	producto_id INTEGER NOT NULL, 
	bodega_id INTEGER NOT NULL, 
	cantidad NUMERIC(14, 3) DEFAULT 0 NOT NULL, 
	PRIMARY KEY (producto_id, bodega_id), 
	CONSTRAINT ck_existencias_cantidad_no_negativa CHECK (cantidad >= 0), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(bodega_id) REFERENCES bodegas (id)
);

CREATE INDEX ix_existencias_bodega_id ON existencias (bodega_id);

CREATE TABLE movimientos (
	id SERIAL NOT NULL, 
	producto_id INTEGER NOT NULL, 
	bodega_id INTEGER NOT NULL, 
	tipo VARCHAR(20) NOT NULL, 
	cantidad NUMERIC(14, 3) NOT NULL, 
	costo_unitario NUMERIC(14, 4), 
	saldo_bodega NUMERIC(14, 3) NOT NULL, 
	saldo_total NUMERIC(14, 3) NOT NULL, 
	fecha TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	documento_tipo VARCHAR(20), 
	documento_id INTEGER, 
	observacion VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(bodega_id) REFERENCES bodegas (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id)
);

CREATE INDEX ix_movimientos_bodega_id ON movimientos (bodega_id);

CREATE INDEX ix_movimientos_fecha ON movimientos (fecha);

CREATE INDEX ix_movimientos_producto_id ON movimientos (producto_id);

CREATE INDEX ix_movimientos_usuario_id ON movimientos (usuario_id);

CREATE TABLE producto_proveedor (
	producto_id INTEGER NOT NULL, 
	proveedor_id INTEGER NOT NULL, 
	costo_referencia NUMERIC(14, 4) DEFAULT 0 NOT NULL, 
	PRIMARY KEY (producto_id, proveedor_id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(proveedor_id) REFERENCES proveedores (id)
);

CREATE INDEX ix_producto_proveedor_proveedor_id ON producto_proveedor (proveedor_id);

CREATE TABLE salida_detalle (
	id SERIAL NOT NULL, 
	salida_id INTEGER NOT NULL, 
	producto_id INTEGER NOT NULL, 
	cantidad NUMERIC(14, 3) NOT NULL, 
	costo_unitario NUMERIC(14, 4) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(salida_id) REFERENCES salidas (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id)
);

CREATE INDEX ix_salida_detalle_producto_id ON salida_detalle (producto_id);

CREATE INDEX ix_salida_detalle_salida_id ON salida_detalle (salida_id);

CREATE TABLE traslados (
	id SERIAL NOT NULL, 
	producto_id INTEGER NOT NULL, 
	bodega_origen_id INTEGER NOT NULL, 
	bodega_destino_id INTEGER NOT NULL, 
	cantidad NUMERIC(14, 3) NOT NULL, 
	usuario_id INTEGER NOT NULL, 
	fecha TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	observacion VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id), 
	FOREIGN KEY(bodega_origen_id) REFERENCES bodegas (id), 
	FOREIGN KEY(bodega_destino_id) REFERENCES bodegas (id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id)
);

CREATE INDEX ix_traslados_bodega_destino_id ON traslados (bodega_destino_id);

CREATE INDEX ix_traslados_bodega_origen_id ON traslados (bodega_origen_id);

CREATE INDEX ix_traslados_producto_id ON traslados (producto_id);

CREATE INDEX ix_traslados_usuario_id ON traslados (usuario_id);
