#!/usr/bin/env python3
"""
Main - Punto de entrada principal del sistema S.A.N.D.R.A.
Integra el receptor de SMS con el servidor API
"""

import logging
import signal
import sys
import threading
import time
from typing import Optional

from sms_receiver import SMSReceiver
from api_server import notificar_nueva_alerta, run_server
from database import Database

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/main.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Variables globales
sms_receiver: Optional[SMSReceiver] = None
api_thread: Optional[threading.Thread] = None
running = True


def on_sms_received(alerta_data: dict):
    """
    Callback cuando se recibe un SMS
    
    Args:
        alerta_data: Datos de la alerta parseada
    """
    logger.info(f"Nueva alerta recibida: {alerta_data.get('usuario_id')}")
    
    # Notificar vía WebSocket a los clientes conectados
    notificar_nueva_alerta(alerta_data)


def start_api_server():
    """Iniciar servidor API en un hilo separado"""
    try:
        logger.info("Iniciando servidor API...")
        run_server(host='0.0.0.0', port=5000, debug=False)
    except Exception as e:
        logger.error(f"Error en servidor API: {e}")


def signal_handler(sig, frame):
    """Manejar señales de interrupción"""
    global running
    logger.info("Recibida señal de interrupción, cerrando sistema...")
    running = False
    
    if sms_receiver:
        sms_receiver.stop()
        sms_receiver.disconnect()
    
    sys.exit(0)


def main():
    """Función principal"""
    global sms_receiver, api_thread, running
    
    # Registrar manejador de señales
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info("=== Iniciando Sistema S.A.N.D.R.A. ===")
    
    # Inicializar base de datos
    try:
        db = Database()
        logger.info("Base de datos inicializada")
    except Exception as e:
        logger.error(f"Error al inicializar base de datos: {e}")
        return 1
    
    # Iniciar servidor API en hilo separado
    api_thread = threading.Thread(target=start_api_server, daemon=True)
    api_thread.start()
    logger.info("Servidor API iniciado en hilo separado")
    
    # Esperar un momento para que el servidor API se inicie
    time.sleep(2)
    
    # Inicializar receptor de SMS
    try:
        sms_receiver = SMSReceiver(port=None, baudrate=9600)  # Auto-detectar puerto
        
        # Configurar callback
        sms_receiver.on_sms_received = on_sms_received
        
        # Conectar al módulo GSM
        if not sms_receiver.connect():
            logger.error("No se pudo conectar al módulo GSM")
            logger.warning("El sistema continuará sin recepción de SMS")
        else:
            # Configurar módulo
            if sms_receiver.configure_module():
                logger.info("Módulo GSM configurado correctamente")
                
                # Iniciar monitoreo en hilo separado
                monitor_thread = threading.Thread(target=sms_receiver.monitor, daemon=True)
                monitor_thread.start()
                logger.info("Monitoreo de SMS iniciado")
            else:
                logger.warning("No se pudo configurar el módulo GSM completamente")
    
    except Exception as e:
        logger.error(f"Error al inicializar receptor de SMS: {e}")
        logger.warning("El sistema continuará sin recepción de SMS")
    
    # Mantener el programa corriendo
    logger.info("Sistema S.A.N.D.R.A. en ejecución. Presiona Ctrl+C para detener.")
    
    try:
        while running:
            time.sleep(1)
            
            # Verificar que el hilo de API sigue corriendo
            if api_thread and not api_thread.is_alive():
                logger.error("El servidor API se detuvo inesperadamente")
                break
    
    except KeyboardInterrupt:
        logger.info("Interrupción por teclado")
    except Exception as e:
        logger.error(f"Error en bucle principal: {e}")
    finally:
        # Limpiar recursos
        logger.info("Cerrando sistema...")
        if sms_receiver:
            sms_receiver.stop()
            sms_receiver.disconnect()
    
    logger.info("Sistema S.A.N.D.R.A. cerrado")
    return 0


if __name__ == "__main__":
    exit(main())


