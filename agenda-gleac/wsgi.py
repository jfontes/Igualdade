"""Ponto de entrada WSGI (PythonAnywhere: ver deploy/pythonanywhere_wsgi.py).

Localmente:  flask --app agenda run --debug
"""
from agenda import create_app

application = app = create_app()
