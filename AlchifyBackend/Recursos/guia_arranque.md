# En esta guía se explicará cómo arrancar el proyecto en los diferentes modos:

## 1. Modo Terminal
### Modo texto
python NucleoAlchi/main.py

### Modo voz
python NucleoAlchi/main.py --voz

## 2. Modo Servidor Centralita
### Modo texto
python NucleoAlchi/main.py --server

### Modo voz
python NucleoAlchi/main.py --server --voz

## 3. Modo Telefonía
### Levantar servidor de telefonía
uvicorn ServidorTelefonia.telefonia_server:app --port 5050
### Ngrok (en otra terminal)
ngrok http 5050
### Configuración en Twilio

