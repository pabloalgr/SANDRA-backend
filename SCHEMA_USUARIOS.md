# Esquema de Base de Datos - Usuarios

## Tabla: `usuarios`

Estructura completa para almacenar información de usuarios del sistema S.A.N.D.R.A.

### Campos

| Campo | Tipo | Descripción | Restricciones |
|-------|------|-------------|---------------|
| `usuario_id` | TEXT | Identificador único del usuario (ej: SAND-001) | PRIMARY KEY, NOT NULL |
| `nombre` | TEXT | Nombre del usuario | NOT NULL |
| `apellido` | TEXT | Apellido del usuario | |
| `telefono` | TEXT | Número de teléfono | |
| `email` | TEXT | Correo electrónico | |
| `fecha_nacimiento` | DATE | Fecha de nacimiento | |
| `direccion` | TEXT | Dirección completa | |
| `ciudad` | TEXT | Ciudad de residencia | |
| `provincia` | TEXT | Provincia/Estado | |
| `codigo_postal` | TEXT | Código postal | |
| `grupo_vulnerable` | TEXT | Grupo vulnerable (adulto mayor, embarazada, niño, etc.) | |
| `contacto_emergencia_nombre` | TEXT | Nombre del contacto de emergencia | |
| `contacto_emergencia_telefono` | TEXT | Teléfono del contacto de emergencia | |
| `contacto_emergencia_relacion` | TEXT | Relación con el contacto (familiar, amigo, etc.) | |
| `activo` | INTEGER | Estado del usuario (1=activo, 0=inactivo) | DEFAULT 1 |
| `fecha_registro` | DATETIME | Fecha de registro en el sistema | DEFAULT CURRENT_TIMESTAMP |
| `fecha_ultima_alerta` | DATETIME | Fecha de la última alerta enviada | |
| `total_alertas` | INTEGER | Contador total de alertas enviadas | DEFAULT 0 |
| `notas` | TEXT | Notas adicionales sobre el usuario | |
| `creado_at` | DATETIME | Fecha de creación del registro | DEFAULT CURRENT_TIMESTAMP |
| `actualizado_at` | DATETIME | Fecha de última actualización | DEFAULT CURRENT_TIMESTAMP |

### Índices

- `idx_usuarios_activo`: Índice sobre el campo `activo` para búsquedas rápidas
- `idx_usuarios_telefono`: Índice sobre el campo `telefono` para búsquedas por teléfono
- `idx_usuarios_grupo`: Índice sobre el campo `grupo_vulnerable` para filtros por grupo

### Métodos Disponibles

#### `insert_usuario(usuario_data: Dict[str, Any]) -> bool`
Inserta un nuevo usuario o actualiza uno existente.

**Parámetros:**
- `usuario_data`: Diccionario con todos los campos del usuario

**Ejemplo:**
```python
usuario_data = {
    'usuario_id': 'SAND-001',
    'nombre': 'María',
    'apellido': 'González',
    'telefono': '+543701234567',
    'email': 'maria@example.com',
    'fecha_nacimiento': '1950-05-15',
    'direccion': 'Calle Principal 123',
    'ciudad': 'Pirané',
    'provincia': 'Formosa',
    'codigo_postal': '3606',
    'grupo_vulnerable': 'adulto_mayor',
    'contacto_emergencia_nombre': 'Juan González',
    'contacto_emergencia_telefono': '+543701234568',
    'contacto_emergencia_relacion': 'hijo',
    'activo': 1,
    'notas': 'Usuario con movilidad reducida'
}
db.insert_usuario(usuario_data)
```

#### `get_usuario(usuario_id: str) -> Optional[Dict[str, Any]]`
Obtiene la información de un usuario específico.

#### `get_usuarios(activo: Optional[bool] = None, grupo_vulnerable: Optional[str] = None, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]`
Obtiene una lista de usuarios con filtros opcionales.

**Parámetros:**
- `activo`: Filtrar por estado activo (True/False)
- `grupo_vulnerable`: Filtrar por grupo vulnerable
- `limit`: Límite de resultados (default: 100)
- `offset`: Offset para paginación (default: 0)

#### `delete_usuario(usuario_id: str) -> bool`
Marca un usuario como inactivo (soft delete).

#### `actualizar_estadisticas_usuario(usuario_id: str) -> bool`
Actualiza las estadísticas de un usuario (total de alertas, última alerta).

### Grupos Vulnerables Sugeridos

- `adulto_mayor`: Adultos mayores
- `embarazada`: Mujeres embarazadas
- `nino`: Niños
- `discapacidad`: Personas con discapacidad
- `enfermedad_cronica`: Personas con enfermedades crónicas
- `otro`: Otros grupos vulnerables

### Relación con Alertas

La tabla `usuarios` se relaciona con la tabla `alertas` mediante el campo `usuario_id`. Cada alerta puede tener un usuario asociado, y cada usuario puede tener múltiples alertas.



