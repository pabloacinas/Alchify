from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.section import WD_SECTION_START


OUTPUT = "Propuesta_Precios_y_Costes_Alchify.docx"

# Preset: contract_negotiation_brief, with a named Alchify brand override.
NAVY = "101820"
ORANGE = "F57C00"
ORANGE_DARK = "C85F00"
LIGHT_ORANGE = "FFF2E6"
LIGHT_GRAY = "F2F4F7"
MID_GRAY = "667085"
LINE_GRAY = "D0D5DD"
WHITE = "FFFFFF"
CONTENT_WIDTH_DXA = 9360


def set_run_font(run, size=11, color=NAVY, bold=None, italic=None):
    run.font.name = "Calibri"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_cell_border(cell, **kwargs):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        if edge not in kwargs:
            continue
        edge_data = kwargs.get(edge)
        tag = "w:{}".format(edge)
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        for key, value in edge_data.items():
            element.set(qn("w:{}".format(key)), str(value))


def set_table_geometry(table, widths):
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    tbl_w = tbl_pr.first_child_found_in("w:tblW")
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths)))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.first_child_found_in("w:tblInd")
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")
    grid = tbl.tblGrid
    for col, width in zip(grid.gridCol_lst, widths):
        col.set(qn("w:w"), str(width))
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(width))
            tc_w.set(qn("w:type"), "dxa")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_paragraph_border(paragraph, color=ORANGE, size="10", space="1"):
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), space)
    bottom.set(qn("w:color"), color)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def set_page_number(paragraph):
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)


def add_text(doc, text, style=None, bold_prefix=None):
    p = doc.add_paragraph(style=style)
    if bold_prefix and text.startswith(bold_prefix):
        first = p.add_run(bold_prefix)
        set_run_font(first, bold=True)
        rest = p.add_run(text[len(bold_prefix):])
        set_run_font(rest)
    else:
        r = p.add_run(text)
        set_run_font(r)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_numbered(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size={1: 16, 2: 13, 3: 12}[level], color=ORANGE if level < 3 else ORANGE_DARK, bold=True)
    return p


def add_table(doc, headers, rows, widths, emphasize_first=False):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_geometry(table, widths)
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for cell, label in zip(hdr.cells, headers):
        set_cell_shading(cell, NAVY)
        set_cell_border(cell, top={"val": "single", "sz": "4", "color": NAVY}, bottom={"val": "single", "sz": "4", "color": NAVY}, left={"val": "single", "sz": "4", "color": NAVY}, right={"val": "single", "sz": "4", "color": NAVY})
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(label)
        set_run_font(r, size=9.5, color=WHITE, bold=True)
    for row_idx, values in enumerate(rows):
        cells = table.add_row().cells
        for idx, (cell, value) in enumerate(zip(cells, values)):
            set_cell_shading(cell, LIGHT_ORANGE if (emphasize_first and row_idx == 0) else WHITE)
            set_cell_border(cell, top={"val": "single", "sz": "3", "color": LINE_GRAY}, bottom={"val": "single", "sz": "3", "color": LINE_GRAY}, left={"val": "single", "sz": "3", "color": LINE_GRAY}, right={"val": "single", "sz": "3", "color": LINE_GRAY})
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(value))
            set_run_font(r, size=9.5, bold=(idx == 0 and emphasize_first and row_idx == 0))
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_callout(doc, label, text):
    table = doc.add_table(rows=1, cols=1)
    set_table_geometry(table, [CONTENT_WIDTH_DXA])
    cell = table.cell(0, 0)
    set_cell_shading(cell, LIGHT_ORANGE)
    set_cell_border(cell, top={"val": "single", "sz": "8", "color": ORANGE}, bottom={"val": "single", "sz": "3", "color": "F2B37E"}, left={"val": "single", "sz": "3", "color": "F2B37E"}, right={"val": "single", "sz": "3", "color": "F2B37E"})
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    a = p.add_run(label + " ")
    set_run_font(a, size=10.5, color=ORANGE_DARK, bold=True)
    b = p.add_run(text)
    set_run_font(b, size=10.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string(NAVY)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for name, size, before, after, color in [
        ("Heading 1", 16, 14, 8, ORANGE),
        ("Heading 2", 13, 11, 6, ORANGE),
        ("Heading 3", 12, 8, 4, ORANGE_DARK),
    ]:
        style = doc.styles[name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
    for style_name in ("List Bullet", "List Number"):
        style = doc.styles[style_name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        style.font.size = Pt(11)


def configure_section(section):
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    header = section.header
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("ALCHIFY  |  ESTRATEGIA DE PRECIOS Y PROPUESTA TERRASTUR")
    set_run_font(r, size=8.5, color=MID_GRAY, bold=True)
    set_paragraph_border(p, color=LINE_GRAY, size="4")

    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run("Documento de trabajo  |  Página ")
    set_run_font(r, size=8.5, color=MID_GRAY)
    set_page_number(p)


def build_document():
    doc = Document()
    configure_section(doc.sections[0])
    configure_styles(doc)

    # Opening: memo masthead with an Alchify-brand title treatment.
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("DOCUMENTO DE TRABAJO")
    set_run_font(r, size=10, color=ORANGE_DARK, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("Estrategia de precios y propuesta para Terrastur")
    set_run_font(r, size=26, color=NAVY, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(16)
    r = p.add_run("Alchify | Borrador editable para negociación, piloto y despliegue multi-restaurante")
    set_run_font(r, size=13, color=MID_GRAY)

    meta = doc.add_table(rows=3, cols=2)
    set_table_geometry(meta, [1800, 7560])
    metadata = [
        ("Estado", "Borrador v0.1 - modificar libremente antes de compartir"),
        ("Fecha", "30 de agosto de 2026"),
        ("Uso", "Referencia interna y base para una propuesta comercial a Grupo Terrastur"),
    ]
    for row, (label, value) in zip(meta.rows, metadata):
        set_cell_shading(row.cells[0], LIGHT_GRAY)
        for cell in row.cells:
            set_cell_border(cell, top={"val": "single", "sz": "3", "color": LINE_GRAY}, bottom={"val": "single", "sz": "3", "color": LINE_GRAY}, left={"val": "single", "sz": "3", "color": LINE_GRAY}, right={"val": "single", "sz": "3", "color": LINE_GRAY})
        a = row.cells[0].paragraphs[0].add_run(label)
        set_run_font(a, size=10, bold=True)
        b = row.cells[1].paragraphs[0].add_run(value)
        set_run_font(b, size=10)
    doc.add_paragraph()

    add_callout(doc, "RECOMENDACIÓN PRINCIPAL.", "No vender a Terrastur por 169 EUR/mes para todo el grupo. Presentar un piloto en un local y, si funciona, un contrato de grupo de 1.290 EUR/mes con compromiso anual o 1.490 EUR/mes sin permanencia.")

    add_heading(doc, "1. Resumen ejecutivo")
    add_text(doc, "Alchify no es solo un chatbot. El producto ya reúne asistente de voz con IA generativa, reservas en tiempo real, gestión de mesas y zonas, aplicación operativa, WhatsApp, SMS, transferencia al personal, personalización por restaurante y un backend multi-restaurante desplegable de forma aislada.")
    add_text(doc, "El precio debe reflejar esta plataforma y el riesgo operativo que se asume. Un precio demasiado bajo no solo reduce el margen: para una cadena grande puede transmitir que la solución no tiene soporte, capacidad ni integración suficiente.")
    add_bullet(doc, "El ticket medio de 20-30 EUR no obliga a bajar el precio: la alta afluencia aumenta el coste de no atender llamadas.")
    add_bullet(doc, "La unidad comercial correcta es el minuto de voz, no la llamada, porque los costes principales dependen de duración.")
    add_bullet(doc, "La integración con CoverManager o Bookline debe facturarse como implantación y mantenimiento, nunca como una diferencia simbólica.")

    add_heading(doc, "2. Propuesta recomendada para Grupo Terrastur")
    add_heading(doc, "2.1 Fase 1: piloto en un restaurante", level=2)
    add_table(doc,
        ["Elemento", "Propuesta"],
        [
            ("Duración", "45 días"),
            ("Precio", "990 EUR, todo incluido"),
            ("Incluye", "Configuración, personalización, formación, 500 minutos de voz, WhatsApp, aplicación y soporte"),
            ("Éxito", "Llamadas atendidas, reservas completadas, transferencias, duración media y errores"),
            ("Continuidad", "El importe del piloto se descuenta de la implantación del despliegue de grupo"),
        ], [2400, 6960])

    add_heading(doc, "2.2 Fase 2: despliegue en seis restaurantes", level=2)
    add_table(doc,
        ["Concepto", "Recomendación"],
        [
            ("Implantación e integración", "3.000-4.500 EUR, según API, datos, pruebas y formación"),
            ("Cuota mensual", "1.490 EUR/mes"),
            ("Oferta anual", "1.290 EUR/mes con compromiso anual"),
            ("Límite mínimo", "No bajar de 990 EUR/mes para el grupo completo"),
            ("Uso incluido", "4.500 minutos de voz compartidos y 6.000 mensajes de WhatsApp"),
            ("Excesos", "0,15 EUR/minuto de voz y 0,02 EUR/mensaje de WhatsApp"),
            ("SMS", "0,16 EUR por segmento"),
        ], [2600, 6760], emphasize_first=True)
    add_text(doc, "La propuesta incluye seis configuraciones de restaurante, voz, reservas directas por WhatsApp, aplicación operativa, gestión de mesas y zonas, disponibilidad en tiempo real, soporte y una integración externa cuando el proveedor facilite API y permisos. Las cuotas y licencias de terceros deben quedar expresamente excluidas o repercutidas.")
    add_callout(doc, "ARGUMENTO DE ROI.", "Con un ticket medio de 20-30 EUR y una mesa media de 2,5 personas, la cuota de grupo se cubre con aproximadamente 3-5 reservas adicionales por restaurante al mes. Es facturación recuperada, no beneficio neto.")

    add_heading(doc, "3. Catálogo general recomendado por local")
    add_table(doc,
        ["Plan", "Cuota", "Implantación", "Uso incluido", "Alcance"],
        [
            ("Voz", "149 EUR/mes", "290 EUR", "300 min", "Asistente de voz, preguntas frecuentes, solicitudes de reserva y transferencia"),
            ("Reservas Alchify", "249 EUR/mes", "690 EUR", "750 min", "Voz, app, disponibilidad en tiempo real, asignación de mesas y confirmaciones"),
            ("Integrado", "349 EUR/mes", "Desde 1.490 EUR", "1.000 min", "Todo lo anterior, integración externa, WhatsApp y soporte prioritario"),
            ("Grupo/cadena", "A medida", "Desde 3.000 EUR", "Bolsa compartida", "Despliegue multi-sede, piloto, métricas y condiciones específicas"),
        ], [1500, 1450, 1550, 1300, 3560])
    add_text(doc, "Estrategia de entrada opcional: si se quiere conservar una cuota de 169 EUR para los primeros clientes, se debe presentar como precio fundador temporal: precio oficial 249 EUR/mes, descuento fundador de 80 EUR/mes durante 12 meses.")

    add_heading(doc, "4. Modelo de costes")
    add_heading(doc, "4.1 Infraestructura actual", level=2)
    add_text(doc, "El despliegue actual utiliza varios servicios Cloud Run, una base PostgreSQL compartida de tipo db-f1-micro, buckets de recursos por restaurante, Secret Manager, Vertex AI/Gemini Live, Twilio y una web desplegable en Vercel. La base de costes es eficiente para los primeros clientes, pero debe endurecerse antes de vender una operación Enterprise.")
    add_table(doc,
        ["Componente", "Estimación mensual"],
        [
            ("Cloud SQL micro, almacenamiento y copias", "9-12 EUR"),
            ("Cloud Run en reposo con mínimo cero", "Aproximadamente 0 EUR"),
            ("Storage, Artifact Registry y secretos", "Menos de 2 EUR"),
            ("Vercel Pro comercial", "Aproximadamente 17 EUR"),
            ("Números telefónicos y pequeños servicios", "3-15 EUR"),
            ("Total fijo actual estimado", "30-45 EUR/mes"),
        ], [5200, 4160], emphasize_first=False)

    add_heading(doc, "4.2 Coste variable de voz, WhatsApp y SMS", level=2)
    add_table(doc,
        ["Unidad", "Coste interno prudente", "Nota"],
        [
            ("Minuto de voz", "0,04-0,06 EUR", "Telefonía, Media Streams, Gemini Live, contexto, transcripción, Cloud Run y margen de seguridad"),
            ("Llamada media de 3 min", "0,14-0,22 EUR", "Incluye una confirmación típica; depende de ruta telefónica y duración"),
            ("Mensaje WhatsApp", "0,004-0,008 EUR", "Twilio y posibles plantillas Meta; IA de texto es marginal"),
            ("Conversación WhatsApp de 12 mensajes", "0,05-0,10 EUR", "Estimación operativa"),
            ("SMS a España", "Aproximadamente 0,075 EUR/segmento", "El precio recomendado de 0,16 EUR deja margen ante mensajes largos"),
        ], [2200, 2200, 4960])
    add_text(doc, "Consecuencia práctica: 1.500 llamadas de tres minutos son aproximadamente 4.500 minutos. Su coste puede alcanzar 180-270 EUR solo en voz, antes de soporte, impuestos e infraestructura fija. Por ello, una tarifa de 169 EUR con 1.500 llamadas incluidas no es sostenible.")

    add_heading(doc, "4.3 Escenarios de coste para Terrastur", level=2)
    add_table(doc,
        ["Uso mensual del grupo", "Coste aproximado para Alchify", "Lectura"],
        [
            ("4.500 min + 6.000 mensajes", "300-520 EUR", "Compatible con una cuota de grupo de 1.290 EUR/mes"),
            ("9.000 min + 12.000 mensajes", "560-890 EUR", "Exige vigilar consumo y soporte"),
            ("27.000 min: 1.500 llamadas por sede", "Más de 1.300-1.900 EUR", "Una cuota fija de 1.290 EUR perdería dinero"),
        ], [3000, 2800, 3560])

    add_heading(doc, "5. Cómo presentar la venta")
    add_numbered(doc, "Empezar por el dolor: llamadas perdidas, reservas que no se completan y empleados interrumpidos durante el servicio.")
    add_numbered(doc, "Demostrar una conversación real que responda preguntas, consulte disponibilidad, cree la reserva y confirme por WhatsApp.")
    add_numbered(doc, "Proponer el piloto de 45 días en una sede con métricas pactadas antes de hablar del despliegue completo.")
    add_numbered(doc, "Si el piloto supera los indicadores acordados, desplegar por fases en el resto de restaurantes.")
    add_numbered(doc, "Convertir resultados en un informe mensual: atención, conversión, reservas recuperadas, transferencias y excepciones." )

    add_heading(doc, "6. Condiciones que deben quedar por escrito")
    for item in [
        "Qué cubre cada cuota: sedes, números, minutos, mensajes, usuarios y canales.",
        "Qué sincroniza la integración y en qué dirección: disponibilidad, altas, cambios, cancelaciones y datos del cliente.",
        "Costes de CoverManager, Bookline, Twilio, Meta u otros proveedores, siempre separados o repercutidos.",
        "Horario de soporte, SLA, escalado a personal humano y procedimiento ante caída o fallo de entendimiento.",
        "RGPD: encargado de tratamiento, conservación de datos, grabación de llamadas y derechos de los clientes.",
        "Política de uso razonable, exceso de minutos/mensajes, impuestos y permanencia.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "7. Mejoras del borrador visual de planes")
    add_bullet(doc, "No enviar la tabla actual como propuesta principal para Terrastur. Crear una propuesta exclusiva: “Alchify para Grupo Terrastur”.")
    add_bullet(doc, "Recomendar Integrated o un plan único multi-restaurante; Complete no encaja si deben mantener software externo.")
    add_bullet(doc, "Sustituir “llamadas incluidas” por “minutos incluidos” y declarar expresamente que la implantación es pago único.")
    add_bullet(doc, "Agrupar las funciones comunes y comparar solo diferencias. La tabla actual repite demasiadas líneas y es poco legible en móvil.")
    add_bullet(doc, "Cambiar tecnología por resultados: reservas confirmadas, reducción de llamadas perdidas, gestión de picos, transferencias y visibilidad para sala.")
    add_bullet(doc, "Unificar idioma: Básico, Reservas, Integrado y Complementos; sustituir “resguardo” por “confirmación”.")
    add_bullet(doc, "Corregir el texto superior: “Alchify utiliza IA generativa de voz”.")

    add_heading(doc, "8. Preparación técnica antes de una venta Enterprise")
    add_text(doc, "Antes de comprometerse con una cadena de gran afluencia hay que ajustar capacidad, observabilidad y operación. La infraestructura actual es una base sólida, pero no conviene venderla como Enterprise sin estas salvaguardas.")
    add_bullet(doc, "Normalizar concurrencia y máximo de instancias por servicio. Un servicio actual permite concurrencia 80 y hasta 20 instancias, mientras los demás limitan a 4 y una instancia.")
    add_bullet(doc, "Revisar pools de conexiones y capacidad PostgreSQL. Con varias instancias, el micro actual puede agotarse durante picos.")
    add_bullet(doc, "Para Terrastur, presupuestar 100-200 EUR/mes de infraestructura endurecida: base superior o alta disponibilidad, monitorización, alertas y backups.")
    add_bullet(doc, "Hacer pruebas de carga de llamadas simultáneas, fallback a humano y pruebas de integración antes de activar tráfico real.")

    doc.add_page_break()
    add_heading(doc, "9. Fuentes y supuestos")
    add_text(doc, "Las cifras son estimaciones de trabajo sin IVA y deben validarse en las cuentas de facturación antes de firmar. Los precios de proveedores cambian; usar las siguientes páginas como referencia y actualizar la fecha de revisión en cada propuesta.")
    sources = [
        ("Google Vertex AI - Gemini Live pricing", "https://cloud.google.com/vertex-ai/generative-ai/pricing"),
        ("Twilio Voice pricing Spain", "https://www.twilio.com/en-us/voice/pricing/es"),
        ("Twilio WhatsApp pricing", "https://www.twilio.com/en-us/whatsapp/pricing"),
        ("Twilio SMS pricing Spain", "https://www.twilio.com/en-us/sms/pricing/es"),
        ("Google Cloud Run pricing", "https://cloud.google.com/run/pricing"),
        ("Google Cloud SQL pricing", "https://cloud.google.com/sql/pricing"),
        ("Bookline - asistentes IA para restaurantes", "https://bookline.ai/inteligencia-artificial-restaurante"),
        ("CoverManager - tarifas publicadas 2025", "https://www.covermanager.com/es/wp-content/uploads/sites/2/2025/06/CoverManager_Pricing_2025.pdf"),
        ("Banco Central Europeo - tipo de cambio EUR/USD", "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.pl.html"),
    ]
    for title, url in sources:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(title + ": ")
        set_run_font(r, size=9.5, bold=True)
        r = p.add_run(url)
        set_run_font(r, size=9.5, color=MID_GRAY)

    add_heading(doc, "10. Antes de enviar al cliente", level=2)
    add_bullet(doc, "Validar el volumen real de minutos, mensajes y llamadas por restaurante antes de cerrar la bolsa incluida.")
    add_bullet(doc, "Confirmar si Terrastur conservará CoverManager/Bookline o sustituirá la gestión de reservas por Alchify.")
    add_bullet(doc, "Convertir este documento interno en una propuesta comercial específica con alcance, calendario y métricas del piloto.")

    doc.save(OUTPUT)


if __name__ == "__main__":
    build_document()
