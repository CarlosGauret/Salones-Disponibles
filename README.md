# Dashboard de Salones (Streamlit)

## Ejecutar

```powershell
pip install -r requirements.txt
streamlit run app.py
```

## Fuente de datos

La app permite:
- Subir un archivo Excel (`.xlsx`) desde la barra lateral.
- O usar una ruta local (por defecto: `C:\Users\USER\Downloads\libres_salones.xlsx`).

## Funcionalidades

- Ver salones libres por día y rango horario.
- Ver salones ocupados (con curso, docente y sección).
- Ver mapa de ocupación por bloques de 1 hora.
