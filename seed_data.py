#!/usr/bin/env python3
"""
Script de inicialización para poblar la base de datos con datos de prueba.

Ejecuta:
    python backend/seed_data.py
"""

from datetime import datetime, timedelta

from database import Database


def crear_usuarios_demo(db: Database):
    usuarios = [
        {
            "usuario_id": "SAND-001",
            "nombre": "Marta",
            "apellido": "González",
            "telefono": "+54 370 4567890",
            "email": "marta@example.com",
            "ciudad": "Pirané",
            "provincia": "Formosa",
            "grupo_vulnerable": "Adulto mayor",
            "activo": 1,
        },
        {
            "usuario_id": "SAND-005",
            "nombre": "Carmen",
            "apellido": "López",
            "telefono": "+54 370 4561234",
            "email": "carmen@example.com",
            "ciudad": "Pirané",
            "provincia": "Formosa",
            "grupo_vulnerable": "Adulto mayor",
            "activo": 1,
        },
        {
            "usuario_id": "SAND-012",
            "nombre": "Roberto",
            "apellido": "Díaz",
            "telefono": "+54 370 4569876",
            "email": "roberto@example.com",
            "ciudad": "Pirané",
            "provincia": "Formosa",
            "grupo_vulnerable": "Riesgo cardíaco",
            "activo": 1,
        },
        {
            "usuario_id": "SAND-018",
            "nombre": "Ana",
            "apellido": "Martínez",
            "telefono": "+54 370 4562345",
            "email": "ana@example.com",
            "ciudad": "Pirané",
            "provincia": "Formosa",
            "grupo_vulnerable": "Adulto mayor",
            "activo": 1,
        },
    ]

    for usuario in usuarios:
        db.insert_usuario(usuario)


def crear_alertas_demo(db: Database):
    base_time = datetime.now()
    alertas = [
        {
            "usuario_id": "SAND-001",
            "latitud": -25.7423,
            "longitud": -59.1102,
            "tipo_alerta": "SOS",
            "estado": "activa",
            "telefono_origen": "+54 370 4567890",
            "mensaje_raw": "SAND-001|LAT:-25.7423|LON:-59.1102|SOS",
            "timestamp": (base_time - timedelta(minutes=5)).isoformat(),
        },
        {
            "usuario_id": "SAND-005",
            "latitud": -25.7448,
            "longitud": -59.1089,
            "tipo_alerta": "EXTRAVIADO",
            "estado": "confirmada",
            "telefono_origen": "+54 370 4561234",
            "mensaje_raw": "SAND-005|LAT:-25.7448|LON:-59.1089|EXTRAVIADO",
            "timestamp": (base_time - timedelta(minutes=15)).isoformat(),
        },
        {
            "usuario_id": "SAND-012",
            "latitud": -25.7401,
            "longitud": -59.1125,
            "tipo_alerta": "SOS",
            "estado": "resuelta",
            "telefono_origen": "+54 370 4569876",
            "mensaje_raw": "SAND-012|LAT:-25.7401|LON:-59.1125|SOS",
            "timestamp": (base_time - timedelta(hours=1)).isoformat(),
        },
    ]

    for alerta in alertas:
        db.insert_alerta(alerta)


def crear_admin(db: Database):
    admin_email = "admin@sandra.local"
    with db._get_connection() as conn:  # pylint: disable=protected-access
        cursor = conn.cursor()
        cursor.execute(
            "SELECT usuario_id FROM usuarios_sistema WHERE email = ?",
            (admin_email,),
        )
        exists = cursor.fetchone()

    if exists:
        print("✔ Usuario administrador ya existe.")
        return

    admin_id = db.crear_usuario_sistema(
        {
            "nombre": "Admin",
            "apellido": "SANDRA",
            "email": admin_email,
            "password": "admin123",
            "rol": "administrador",
        }
    )

    if admin_id:
        print("✔ Usuario admin creado: admin@sandra.local / admin123")
    else:
        print("✖ No se pudo crear el usuario admin.")


def main():
    db = Database()
    crear_usuarios_demo(db)
    crear_alertas_demo(db)
    crear_admin(db)
    print("Base de datos inicializada con datos de ejemplo.")


if __name__ == "__main__":
    main()

