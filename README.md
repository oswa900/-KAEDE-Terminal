# KAEDE Terminal

Terminal para la consola hecha en Python con [Textual](https://textual.textualize.io/).
Muestra en vivo el uso de CPU, RAM y disco junto con los procesos que más consumen, y
ejecuta tanto comandos propios como comandos del sistema.

## Requisitos

- Python 3.9 o superior
- Las dependencias de `requirements.txt`: textual, rich y psutil

## Instalación y uso

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

## Comandos propios

| Comando    | Qué hace                                         |
|------------|--------------------------------------------------|
| `help`     | Muestra los comandos disponibles                 |
| `clear`    | Limpia la terminal                               |
| `sysinfo`  | Muestra información detallada del sistema        |
| `neofetch` | Resumen del sistema con arte, al estilo neofetch |
| `matrix`   | Muestra un efecto Matrix breve                   |
| `history`  | Muestra el historial de comandos                 |
| `cd <ruta>`| Cambia la carpeta actual                         |
| `theme`    | Cambia el tema: `dark`, `monokai` o `nord`       |
| `exit`     | Cierra KAEDE Terminal                            |

Cualquier otro texto se ejecuta como comando del sistema en la carpeta actual.

## Atajos de teclado

| Tecla          | Acción                       |
|----------------|------------------------------|
| `↑` / `↓`      | Recorre el historial         |
| `Ctrl+L`       | Limpia la terminal           |
| `Ctrl+T`       | Cambia al siguiente tema     |
| `Ctrl+C`, `Esc`| Sale                         |

## Estructura

```
app.py          Aplicación Textual: paneles, comandos y monitor del sistema
terminal.tcss   Hoja de estilos de la interfaz
requirements.txt
```
