import os
tests = ['test_ubicaciones.py', 'test_reservas.py', 'test_multi_mesas.py']
for f in tests:
    with open(f, 'r', encoding='utf-8') as file:
        content = file.read()
    
    content = content.replace('("comedor", "Comedor")', '("1", "Comedor")')
    content = content.replace('("terraza", "Terraza")', '("2", "Terraza")')
    content = content.replace(', "comedor")', ', "1")')
    content = content.replace(', "terraza")', ', "2")')
    content = content.replace('ubicacion_id="comedor"', 'ubicacion_id="1"')
    content = content.replace('ubicacion_id="terraza"', 'ubicacion_id="2"')
    content = content.replace('== "comedor"', '== "1"')
    content = content.replace('== "terraza"', '== "2"')
    content = content.replace('r["ubicacion_id"], "comedor"', 'r["ubicacion_id"], "1"')
    content = content.replace('r["ubicacion_id"], "terraza"', 'r["ubicacion_id"], "2"')
    content = content.replace("'comedor', 'confirmada'", "'1', 'confirmada'")
    
    with open(f, 'w', encoding='utf-8') as file:
        file.write(content)
print('Tests actualizados')
