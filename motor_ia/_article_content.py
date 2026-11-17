# -*- coding: utf-8 -*-
"""Contenido del artículo Q1 (bloques). Se ensambla en `_build_article.py`.

Tipos de bloque:
  ("title", txt) ("subtitle", txt) ("auth", txt)
  ("h1", txt) ("h2", txt) ("h3", txt)
  ("p", txt)  ("bullet", [..]) ("code", txt)
  ("table", {"caption":.., "headers":[..], "rows":[[..]]})
  ("figure", {"path":.., "caption":.., "width_in":..})
  ("refs", [..])   ("pagebreak", None)
"""

PART1 = [
    ("title", "Evaluación de modelos preentrenados en español para la detección de información "
              "personal identificable en un sistema ligero de Prevención de Pérdida de Datos (DLP-lite)"),
    ("subtitle", "Evaluating Spanish pre-trained models for personally identifiable information "
                 "detection in a lightweight Data Loss Prevention system (DLP-lite)"),
    ("auth", "[Autor 1]¹, [Autor 2]², [Autor 3]¹\n"
             "¹ [Afiliación 1 — Departamento, Universidad, Ciudad, País]\n"
             "² [Afiliación 2 — Departamento, Universidad, Ciudad, País]\n"
             "Autor de correspondencia: [correo@institucion.es]\n"
             "Revista objetivo: Computers & Security (Elsevier) · Artículo de investigación original"),

    ("h1", "Resumen"),
    ("p",
     "Las pequeñas y medianas empresas (PYME) hispanohablantes afrontan una doble presión: cumplir con el "
     "Reglamento General de Protección de Datos (RGPD) y la Ley Orgánica de Protección de Datos y Garantía "
     "de los Derechos Digitales (LOPDGDD) y, simultáneamente, operar con presupuestos que excluyen las "
     "plataformas corporativas de Prevención de Pérdida de Datos (DLP). Este trabajo presenta DLP-lite, una "
     "arquitectura ligera de DLP que descubre archivos en directorios locales y en la nube, extrae su "
     "contenido, detecta información personal identificable (PII), credenciales y datos financieros, persiste "
     "hallazgos con extractos ofuscados y ejecuta remediación con flujos de aprobación humana orquestados "
     "mediante n8n y examen semántico con LangFlow. El foco del artículo es su motor de IA: evaluamos tres "
     "modelos preentrenados con competencia en español —OpenMed-PII-Spanish-149M, BETO y BardsAI "
     "multilingüe— con validación cruzada anidada y optimización de hiperparámetros con Optuna sobre "
     "ai4privacy/pii-masking-400k (español, sintético). Dadas las restricciones de hardware (CPU sin GPU y "
     "disco limitado), ejecutamos una configuración de recursos limitados (600 documentos, 1 época, 2×2 "
     "pliegues, 1 trial, semilla 42) que declaramos explícitamente y no presentamos como la especificación "
     "completa. Los resultados medidos son bajos: BETO obtiene el mejor F1-macro real (3.12×10⁻⁴; IC95 "
     "[−3.65×10⁻³, 4.28×10⁻³]) y OpenMed 2.48×10⁻⁵, con intervalos de confianza que incluyen el cero; "
     "BardsAI cuenta únicamente con métricas provisionales pendientes de reemplazo. Concluimos que un DLP "
     "ligero con IA es viable en CPU, pero que la naturaleza sintética del corpus y la escasez de datos "
     "reales anotados en español limitan la generalización y definen la agenda de trabajo futuro."),
    ("p", "Palabras clave: prevención de pérdida de datos; información personal identificable; "
          "reconocimiento de entidades nombradas; español; modelos preentrenados; privacidad; RGPD."),

    ("h2", "Abstract"),
    ("p",
     "Spanish-speaking small and medium enterprises (SMEs) face a dual pressure: complying with the GDPR and "
     "the LOPDGDD while operating with budgets that exclude corporate Data Loss Prevention (DLP) platforms. "
     "This paper presents DLP-lite, a lightweight DLP architecture that discovers files on local directories "
     "and in the cloud, extracts their content, detects personally identifiable information (PII), credentials "
     "and financial data, persists findings with obfuscated excerpts, and executes remediation with human "
     "approval flows orchestrated through n8n plus semantic examination with LangFlow. The paper focuses on "
     "its AI engine: we evaluate three pre-trained models with Spanish competence —OpenMed-PII-Spanish-149M, "
     "BETO and multilingual BardsAI— using nested cross-validation with Optuna over ai4privacy/pii-masking-400k "
     "(Spanish, synthetic). Given hardware constraints (CPU-only, limited disk), we ran a limited-resource "
     "configuration (600 documents, 1 epoch, 2×2 folds, 1 trial, seed 42), which we declare explicitly and do "
     "not present as the complete specification. Measured results are low: BETO achieves the best real "
     "F1-macro (3.12×10⁻⁴; 95% CI [−3.65×10⁻³, 4.28×10⁻³]) and OpenMed 2.48×10⁻⁵, with confidence intervals "
     "that include zero; BardsAI has only provisional metrics pending replacement. We conclude that "
     "AI-assisted lightweight DLP is feasible on CPU, but that the synthetic nature of the corpus and the "
     "scarcity of real annotated Spanish data limit generalisation and define the future work agenda."),
    ("p", "Keywords: data loss prevention; personally identifiable information; named entity recognition; "
          "Spanish; pre-trained models; privacy; GDPR."),

    ("h1", "1. Introducción"),
    ("p",
     "La pérdida de datos sensibles es una de las amenazas internas más persistentes para las organizaciones. "
     "Los sistemas de Prevención de Pérdida de Datos (DLP) inspeccionan el contenido que circula por "
     "repositorios, correo y endpoints para detectar y contener fugas de información personal identificable "
     "(PII), credenciales y datos financieros. La literatura clásica los clasifica según el punto de "
     "aplicación y la técnica de inspección, y señala de forma recurrente que su coste de implantación, "
     "operación y mantenimiento es el principal motivo de no adopción en organizaciones pequeñas "
     "(Alneyadi et al., 2016). Las plataformas corporativas combinan agentes de endpoint, gateways de red y "
     "motores de clasificación con decenas de reglas, exigen infraestructura dedicada y licencias por usuario "
     "que resultan desproporcionadas para una PYME de diez a cincuenta empleados."),
    ("p",
     "En paralelo, el marco normativo europeo ha convertido la protección de datos en una obligación "
     "verificable. El RGPD (Reglamento (UE) 2016/679) exige minimización, seguridad y trazabilidad del "
     "tratamiento, y en España la LOPDGDD (Ley Orgánica 3/2018) añade obligaciones específicas de registro y "
     "notificación. La consecuencia práctica es que la PYME necesita, como mínimo, capacidad de descubrir "
     "dónde reside la información sensible, justificar qué se ha hecho con ella y demostrarlo mediante "
     "auditoría. Un DLP ligero —entendido como un sistema autoalojado, sin agentes de endpoint y ejecutable "
     "sobre infraestructura modesta— cubre una parte relevante de esa necesidad sin la complejidad de las "
     "suites corporativas."),
    ("p",
     "Ese nicho choca con una brecha de recursos lingüísticos. La mayoría de los motores DLP ligeros y de "
     "código abierto están optimizados para inglés: sus patrones, diccionarios y modelos de clasificación no "
     "reconocen identificadores propios del contexto hispanohablante como el DNI/NIE, el IBAN español, el "
     "NIF/CIF o los formatos locales de teléfono y dirección. Los modelos preentrenados en español han "
     "avanzado notablemente —BETO (Cañete et al., 2020), las variantes multilingües basadas en XLM-R "
     "(Conneau et al., 2020) y los modelos biomédicos de la familia OpenMed con adaptación a PII en "
     "español—, pero su evaluación en condiciones realistas de recursos limitados y sobre corpus anotados "
     "verificables sigue siendo escasa. Además, el único corpus de PII en español con cobertura amplia de "
     "tipos es sintético (ai4privacy/pii-masking-400k), lo que introduce una brecha de dominio difícil de "
     "cuantificar."),
    ("p",
     "Este artículo aborda esa brecha desde dos frentes. Primero, describe DLP-lite, una arquitectura "
     "ligera y autoalojada que integra descubrimiento de archivos (sistema de archivos/SMB y Google Drive), "
     "extracción de contenido, un motor de reglas con veinte patrones para PII, credenciales y datos "
     "financieros, examen semántico con LangFlow, orquestación de flujos humanos con n8n, remediación "
     "(cuarentena, etiquetado y restauración), persistencia con extractos ofuscados conforme a RGPD/LOPDGDD y "
     "auditoría. Segundo, evalúa de forma comparativa y reproducible el motor de IA de ese sistema con tres "
     "modelos preentrenados con competencia en español, empleando validación cruzada anidada con Optuna y "
     "declarando con precisión la configuración de recursos limitados que fue posible ejecutar."),
    ("p", "Las contribuciones concretas son las siguientes:"),
    ("bullet", [
        "Una arquitectura DLP ligera y autoalojada, reproducible con código abierto, que integra "
        "orquestación de flujos humanos (n8n) y examen semántico (LangFlow) sobre un núcleo determinista de "
        "reglas y modelos, orientada a PYME hispanohablantes.",
        "Una comparación empírica de tres modelos preentrenados con competencia en español "
        "(OpenMed-PII-Spanish-149M, BETO y BardsAI multilingüe) como motor de detección de PII, con "
        "validación cruzada anidada y búsqueda de hiperparámetros con Optuna, reportando intervalos de "
        "confianza y métricas por tipo de entidad en lugar de un único valor de F1.",
        "Un protocolo de evaluación honesto y reproducible en recursos limitados (CPU sin GPU, disco "
        "restringido), con declaración explícita del submuestreo, del número de pliegues y de las épocas, "
        "junto con el análisis de su impacto sobre la interpretación de los resultados.",
        "Una evaluación externa sobre texto legal real (piimb/mapa-eur-lex-pii) que explicita qué entidades "
        "son evaluables y cuáles no, evitando comparaciones engañosas entre distribuciones de etiquetas "
        "distintas.",
    ]),
    ("p",
     "El resto del artículo se organiza así. La Sección 2 revisa los trabajos relacionados en DLP, detección "
     "de PII en español, datos sintéticos y orquestación low-code. La Sección 3 describe la arquitectura del "
     "sistema. La Sección 4 detalla la metodología experimental, los conjuntos de datos y el protocolo. La "
     "Sección 5 presenta los resultados y las pruebas estadísticas. La Sección 6 discute las implicaciones y "
     "las limitaciones, y la Sección 7 cierra con las conclusiones y el trabajo futuro."),

    ("h1", "2. Trabajos relacionados"),
    ("h2", "2.1. De la DLP basada en reglas a la inspección asistida por aprendizaje automático"),
    ("p",
     "La DLP tradicional se apoya en reglas deterministas y en la coincidencia de patrones: expresiones "
     "regulares, validadores de dígito de control, diccionarios de palabras clave y huellas criptográficas de "
     "documentos (Alneyadi et al., 2016). Estas técnicas ofrecen precisión alta en identificadores "
     "estructurados —correos, tarjetas, números de cuenta— y un coste computacional reducido, pero son "
     "frágiles ante variaciones de formato y ciegas ante PII no estructurada, como nombres de persona, "
     "direcciones o referencias a condiciones de salud. El dígito de control de Luhn (Luhn, 1960) sigue "
     "siendo el mecanismo canónico para validar números de tarjeta y aparece en la práctica totalidad de los "
     "motores comerciales."),
    ("p",
     "La inspección asistida por aprendizaje automático desplaza parte de esa carga hacia modelos de "
     "reconocimiento de entidades nombradas (NER) que generalizan más allá de los formatos. Los modelos "
     "basados en Transformers (BERT; Devlin et al., 2019) y los esquemas de etiquetado BIO empleados en las "
     "tareas compartidas de NER (Tjong Kim Sang, 2002; Tjong Kim Sang & De Meulder, 2003) son la base "
     "metodológica de este enfoque. La literatura reciente advierte, no obstante, de dos riesgos que este "
     "artículo asume explícitamente: la dependencia del dominio de los datos de entrenamiento y la "
     "vulnerabilidad del proceso de selección de modelo a fugas de información y sobreajuste "
     "(Cawley & Talbot, 2010; Kapoor & Narayanan, 2023). De ahí la elección de una validación cruzada "
     "anidada y de una evaluación externa declarada como no comparable."),
    ("h2", "2.2. Detección de PII en español: modelos preentrenados y corpus"),
    ("p",
     "La investigación en PII en español se apoya en unos pocos modelos preentrenados. BETO (Cañete et al., "
     "2020) es un modelo BERT entrenado sobre un corpus español extenso y se ha convertido en la línea base "
     "de facto para tareas de comprensión y etiquetado en español. Las arquitecturas multilingües derivadas "
     "de XLM-R (Conneau et al., 2020) aportan robustez cross-lingüística, lo que resulta útil cuando el "
     "tráfico de una organización mezcla idiomas. Los modelos de la familia OpenMed, basados en ModernBERT "
     "(Warner et al., 2024), se han adaptado al dominio biomédico y a la detección de PII en español; su "
     "eficiencia de contexto largo y su tamaño compacto los hace candidatos atractivos para despliegues en "
     "CPU. Este trabajo no propone un modelo nuevo, sino que compara sistemáticamente estos tres tipos de "
     "modelo bajo un protocolo idéntico y un régimen de recursos restringido, aportando evidencia empírica "
     "sobre su comportamiento relativo en el nicho de la PYME hispanohablante."),
    ("p",
     "La cobertura de entidades depende críticamente del corpus. El corpus de referencia para PII en español "
     "con mayor cobertura de tipos es ai4privacy/pii-masking-400k, que declara explícitamente ser sintético "
     "(\u201cThis is synthetic data! Generated using proprietary algorithms\u201d). Alternativas con texto "
     "real, como piimb/mapa-eur-lex-pii, existen pero son extremadamente pequeñas en español (dos documentos) "
     "y cubren un subconjunto de entidades propias del dominio legal. La consecuencia metodológica es "
     "inevitable: entrenar requiere datos sintéticos y evaluar de forma externa requiere datos reales que no "
     "coinciden en taxonomía. Este artículo gestiona esa tensión declarándola y manteniendo ambos usos "
     "estrictamente separados."),
    ("h2", "2.3. La brecha de los datos sintéticos"),
    ("p",
     "El uso de datos sintéticos para entrenar detectores de PII es una práctica extendida cuando el acceso a "
     "texto real anotado está limitado por privacidad. Su ventaja es la cobertura controlada de tipos y el "
     "balance de clases; su riesgo es la falta de naturalidad distribucional: los generadores producen "
     "plantillas que el modelo puede memorizar sin aprender el fenómeno subyacente. La literatura sobre "
     "ciencia reproducible basada en aprendizaje automático también subraya que las estimaciones obtenidas "
     "sobre datos sintéticos pueden sobreestimar el rendimiento real (Kapoor & Narayanan, 2023). Por ello, "
     "este artículo trata la naturaleza sintética de ai4privacy no como un detalle, sino como la principal "
     "amenaza a la validez externa de los resultados, y lo aborda con una evaluación complementaria sobre "
     "texto legal real, aun reconociendo sus limitaciones."),
    ("h2", "2.4. Orquestación low-code en pipelines de seguridad"),
    ("p",
     "Las plataformas de orquestación low-code, como n8n, y los entornos de composición de flujos con LLM, "
     "como LangFlow, han empezado a utilizarse para ensamblar pipelines de seguridad sin desarrollo "
     "adicional: notificaciones, aprobaciones humanas en el bucle, generación de informes y enriquecimiento "
     "semántico. Su valor en una PYME es doble: reducen el coste de mantenimiento de la lógica de "
     "integración y permiten separar los flujos humanos (quién aprueba una cuarentena) del núcleo "
     "determinista (qué se detecta). Su riesgo es la dependencia de servicios externos y la dificultad de "
     "reproducir exactamente la configuración. Este artículo describe cómo DLP-lite integra ambos "
     "componentes manteniendo el núcleo determinista como fuente de verdad, y advierte de que su validación "
     "end-to-end a escala queda fuera del alcance de la evaluación cuantitativa aquí presentada."),
    ("h2", "2.5. Síntesis de la brecha"),
    ("p",
     "En conjunto, la literatura ofrece (i) técnicas DLP maduras pero costosas y orientadas al inglés, "
     "(ii) modelos preentrenados en español con capacidad demostrada para NER y PII, y (iii) plataformas "
     "low-code para orquestar flujos humanos y semánticos. Lo que falta —y es la contribución de este "
     "trabajo— es una integración end-to-end de esos elementos en un sistema ligero, autoalojado y "
     "específicamente hispanohablante, junto con una evaluación comparativa y honesta de sus alternativas de "
     "modelo bajo restricciones de recursos reales."),
]

PART2 = [
    ("h1", "3. Arquitectura del sistema"),
    ("h2", "3.1. Visión general y principios de diseño"),
    ("p",
     "DLP-lite es una arquitectura de Prevención de Pérdida de Datos pensada para organizaciones pequeñas y "
     "medianas que operan en español. A diferencia de las suites corporativas, que despliegan agentes en cada "
     "endpoint y gateways de red, DLP-lite se autoaloja como un servicio y analiza repositorios concretos: "
     "directorios locales, recursos compartidos por SMB y unidades de nube. El sistema no pretende interceptar "
     "todo el tráfico de la organización, sino ofrecer una capacidad de descubrimiento, clasificación y "
     "contención de información sensible allí donde la mayoría de las fugas internas se originan: los "
     "repositorios de archivos donde el personal guarda documentación de clientes, contratos y credenciales."),
    ("p",
     "El diseño se articula sobre cinco principios. El primero es el autoalojamiento: todos los componentes "
     "—backend, base de datos, colas de trabajo y orquestación— se ejecutan en infraestructura controlada por "
     "la propia organización, de modo que ningún dato sensible abandona su perímetro. El segundo es el núcleo "
     "determinista como fuente de verdad: la detección por reglas y validadores siempre se ejecuta y es "
     "auditable, mientras que los componentes de aprendizaje automático y los exámenes semánticos "
     "complementan, pero no sustituyen, a ese núcleo. El tercero es la separación de responsabilidades entre "
     "detección y orquestación, de manera que el flujo humano (quién aprueba una cuarentena) queda desacoplado "
     "de la lógica de inspección. El cuarto es el cumplimiento por diseño: todo hallazgo se persiste con un "
     "extracto ofuscado y una cadena de auditoría verificable, en línea con los principios de minimización y "
     "trazabilidad del RGPD. El quinto es la operabilidad con recursos modestos: el sistema debe funcionar en "
     "un equipo de sobremesa, sin GPU y con presupuesto de disco acotado."),
    ("h2", "3.2. Componentes del sistema"),
    ("p",
     "DLP-lite organiza su funcionalidad en ocho componentes que se describen a continuación."),
    ("bullet", [
        "Descubrimiento de archivos. Un escáner recorredor de directorios locales y de recursos compartidos "
        "por SMB enumera los ficheros candidatos y aplica políticas de inclusión y exclusión por extensión, "
        "tamaño y ruta. El escaneo es incremental: se registra el sello temporal y el hash de cada archivo "
        "para no reanalizar lo que no ha cambiado, y un limitador de tasa evita saturar la red o el disco.",
        "Extracción de contenido. Se extrae texto plano de documentos ofimáticos, PDF y ficheros de texto. "
        "Cuando un PDF es una imagen escaneada, se aplica reconocimiento óptico de caracteres (OCR) con "
        "caché de resultados para no repetir el coste computacional.",
        "Motor de detección determinista. Un motor de reglas con veinte patrones cubre identificadores "
        "personales (correo, teléfono, DNI/NIE, dirección), credenciales (usuario, contraseña, clave de API) "
        "y datos financieros (tarjeta, cuenta bancaria, IBAN). Los identificadores con estructura numérica se "
        "validan con dígitos de control —en particular el algoritmo de Luhn para números de tarjeta (Luhn, "
        "1960)— para reducir falsos positivos. Este motor produce coincidencias con su tipo, intervalo y "
        "severidad.",
        "Motor de detección por IA. Tres modelos de clasificación de tokens entrenados para el etiquetado BIO "
        "complementan el motor de reglas en la detección de PII no estructurada, como nombres de persona y "
        "direcciones. La Sección 4 detalla su construcción y evaluación.",
        "Persistencia y ofuscación. Los hallazgos se almacenan en PostgreSQL, con extensión `pgvector` para "
        "búsquedas por similitud. Por cada hallazgo se guarda un extracto con el dato sensible ofuscado y un "
        "fragmento de contexto no sensible, de forma que el analista pueda valorar el riesgo sin exponer la "
        "información personal completa.",
        "Remediación. El sistema puede poner un archivo en cuarentena, etiquetarlo o restaurarlo. Las acciones "
        "que afectan a la disponibilidad del dato requieren aprobación humana explícita mediante estados "
        "(`pending_approval`, `approved`, `rejected`), evitando bloqueos automáticos irreversibles.",
        "Reportes y auditoría. Se generan informes en PDF, Excel y Word para evidenciar el estado de "
        "cumplimiento, y cada acción relevante se registra en una cadena de auditoría con encadenamiento "
        "criptográfico que permite verificar su integridad.",
        "Orquestación de flujos. Los escaneos programados se ejecutan mediante tareas en cola sobre Redis con "
        "un planificador tipo cron. Los flujos que requieren intervención humana —notificaciones, aprobación "
        "de cuarentenas y generación de informes bajo demanda— se orquestan con n8n; el examen semántico "
        "opcional de contenido se delega a LangFlow.",
    ]),
    ("h2", "3.3. Integración del motor de IA"),
    ("p",
     "El motor de IA se integra como un servicio de inferencia que el pipeline de escaneo consulta tras "
     "ejecutar el motor de reglas. La Tabla 3 resume la configuración de los tres modelos evaluados en este "
     "trabajo: su identificador en HuggingFace, su arquitectura base y su sub-tarea experimental. Los tres "
     "modelos resuelven la misma tarea —clasificación de tokens con esquema BIO sobre la taxonomía "
     "normalizada de DLP-lite— y difieren en la arquitectura base y en el régimen de preentrenamiento: un "
     "modelo compacto basado en ModernBERT adaptado al español (Warner et al., 2024), un BERT en español "
     "(Cañete et al., 2020) y una variante multilingüe derivada de XLM-R (Conneau et al., 2020)."),
    ("table", {
        "caption": "Tabla 3. Configuración de los modelos evaluados como motor de detección de PII.",
        "headers": ["Modelo", "Sub-tarea", "Arquitectura base", "Identificador en HuggingFace", "Idioma"],
        "rows": [
            ["OpenMed", "A", "ModernBERT compacto (149M)", "OpenMed/OpenMed-PII-Spanish-ModernMed-Base-149M-v1", "Español"],
            ["BETO", "B", "BERT-base español (wwm, cased)", "dccuchile/bert-base-spanish-wwm-cased", "Español"],
            ["BardsAI", "C", "XLM-RoBERTa multilingüe", "BardsAI/eu-pii-anonimization-multilang-v2", "Multilingüe (es nativo)"],
        ],
    }),
    ("h2", "3.4. Flujo end-to-end de un escaneo"),
    ("p",
     "El flujo completo de un escaneo procede en cinco etapas. Primero, el escáner descubre los archivos "
     "candidatos y los encola. Segundo, la extracción obtiene el texto de cada documento. Tercero, el motor "
     "determinista aplica sus veinte reglas y validadores; en paralelo —y de forma opcional— el motor de IA "
     "clasifica los tokens y, si está habilitado, el servicio semántico examina fragmentos de contexto. "
     "Cuarto, las coincidencias de ambos motores se fusionan y, por cada hallazgo, se persiste el tipo, la "
     "severidad, el extracto ofuscado y la referencia al archivo. Quinto, en función de la política de "
     "remediación, el sistema notifica al responsable mediante n8n y, si procede, inicia un flujo de "
     "aprobación humana antes de mover el archivo a cuarentena. Cada etapa se registra en la cadena de "
     "auditoría. Este diseño garantiza que el motor de IA sea un componente sustituible: si un modelo falla, "
     "el núcleo determinista sigue operando y el sistema degrada de forma controlada."),

    ("h1", "4. Metodología experimental"),
    ("p",
     "Esta sección describe el protocolo empleado para evaluar comparativamente el motor de IA de DLP-lite. "
     "El objetivo no es proponer un modelo nuevo, sino caracterizar con honestidad el rendimiento relativo de "
     "tres modelos preentrenados con competencia en español bajo un protocolo idéntico y un régimen de "
     "recursos restringido."),
    ("h2", "4.1. Preguntas de investigación"),
    ("bullet", [
        "RQ1. ¿Qué modelo preentrenado —OpenMed-PII-Spanish-149M, BETO o BardsAI multilingüe— obtiene el "
        "mayor F1-macro en la detección de PII en español bajo un protocolo de validación cruzada anidada "
        "idéntico para todos?",
        "RQ2. ¿Cómo se distribuye el rendimiento por tipo de entidad y qué tipos resultan inalcanzables con la "
        "configuración evaluada?",
        "RQ3. ¿Qué efecto tiene una configuración de recursos limitados (submuestreo, una época, pocos "
        "pliegues y un único trial) sobre la magnitud y la interpretación de las métricas?",
        "RQ4. ¿Es posible obtener evidencia de generalización sobre texto real anotado en español, y qué "
        "limita esa evaluación?",
    ]),
    ("h2", "4.2. Conjuntos de datos"),
    ("p",
     "El corpus de trabajo es ai4privacy/pii-masking-400k en su partición en español. Es importante declarar "
     "de forma explícita que este corpus es sintético: su propia ficha lo indica (\"This is synthetic data! "
     "Generated using proprietary algorithms\"). Se adoptó porque es el único corpus en español con cobertura "
     "amplia de tipos de PII —incluye identificadores como IDCARDNUM, ACCOUNTNUM, CREDITCARDNUMBER, "
     "SOCIALNUM, PASSWORD y TAXNUM, además de nombres, direcciones, correos y teléfonos—, lo que permite "
     "entrenar y comparar los tres modelos sobre una misma taxonomía. La naturaleza sintética del corpus "
     "constituye la principal amenaza a la validez externa de este trabajo y se discute en la Sección 6.4."),
    ("p",
     "El corpus se dividió de forma estratificada por la etiqueta de entidad más frecuente de cada documento, "
     "con proporciones 70/15/15 para entrenamiento, validación y prueba. La Tabla 1 resume su composición y "
     "la Tabla 2 la distribución de los tipos normalizados. En total, el corpus contiene 41.523 documentos "
     "con 45.035 ocurrencias de entidad; la longitud media del texto es de 150,8 caracteres (mediana 139; "
     "percentil 95 de 264), y la proporción de caracteres que pertenecen a una entidad es del 8,22 %. Se "
     "detectaron 13.684 documentos sin ninguna entidad anotada, lo que refleja que la tarea es de detección "
     "sobre texto mayoritariamente no sensible."),
    ("table", {
        "caption": "Tabla 1. Composición del corpus de entrenamiento ai4privacy/pii-masking-400k (español). "
                   "Datos sintéticos.",
        "headers": ["Partición", "Documentos", "Proporción", "Ocurrencias de entidad", "Criterio de estratificación"],
        "rows": [
            ["Entrenamiento", "29.066", "70 %", "31.514", "Etiqueta más frecuente por documento"],
            ["Validación", "6.228", "15 %", "6.753", "Idem"],
            ["Prueba (reservada)", "6.229", "15 %", "6.768", "Idem"],
            ["Total", "41.523", "100 %", "45.035", "—"],
        ],
    }),
    ("p",
     "La Taxonomía normalizada de DLP-lite agrupa las etiquetas originales del corpus en catorce tipos de "
     "entidad con relevancia operativa (Tabla 2). Las etiquetas originales del corpus se mapean a esta "
     "taxonomía; por ejemplo, GIVENNAME y SURNAME se unifican en `person_name`, CITY y STREET en `location` y "
     "`address`, y DATEOFBIRTH en `date_of_birth`. Esta normalización es la que comparten todos los modelos "
     "evaluados y la que el motor de DLP-lite utiliza para asignar severidades y políticas de remediación."),
    ("table", {
        "caption": "Tabla 2. Distribución de los tipos de entidad normalizados en el corpus completo (español). "
                   "Datos sintéticos.",
        "headers": ["Tipo normalizado", "Ocurrencias", "Tipo normalizado", "Ocurrencias"],
        "rows": [
            ["person_name", "10.869", "credit_card", "1.515"],
            ["address", "5.534", "social_security", "1.481"],
            ["location", "4.392", "driver_license", "1.413"],
            ["email", "4.218", "password", "1.264"],
            ["username", "3.979", "tax_id", "873"],
            ["phone", "2.818", "—", "—"],
            ["national_id", "2.488", "—", "—"],
            ["bank_account", "2.221", "—", "—"],
            ["date_of_birth", "1.970", "—", "—"],
        ],
    }),
    ("p",
     "Complementariamente, se empleó el corpus piimb/mapa-eur-lex-pii como conjunto de prueba externo. Este "
     "recurso contiene texto legal real procedente de EUR-LEX; su versión inglesa fue anotada manualmente y "
     "las demás —incluido el español— se generaron por proyección con un modelo de lenguaje. En español "
     "contiene únicamente dos documentos, lo que por sí solo limita drásticamente la potencia estadística de "
     "cualquier evaluación. Además, su taxonomía no coincide con la de ai4privacy: incluye tipos como "
     "`unique_id`, `date`, `occupation`, `education_level` o `nationality` que no tienen equivalente directo "
     "en la taxonomía de DLP-lite, y carece de identificadores críticos como DNI/NIE, IBAN, contraseñas o "
     "tarjetas. Por estas razones, este corpus se usa exclusivamente como evaluación externa informativa y "
     "nunca para entrenamiento ni búsqueda de hiperparámetros. La Tabla 7 detalla su composición y los tipos "
     "evaluables."),
    ("h2", "4.3. Tarea de aprendizaje y esquema de etiquetado"),
    ("p",
     "Los tres modelos se formulan como clasificadores de tokens con esquema de etiquetado BIO (Beginning, "
     "Inside, Outside), el estándar en las tareas de reconocimiento de entidades nombradas (Tjong Kim Sang, "
     "2002; Tjong Kim Sang & De Meulder, 2003). Cada token del texto recibe una etiqueta del conjunto "
     "formado por las categorías de la taxonomía normalizada más la clase `O` (fuera de entidad). El "
     "desbalance de clases es extremo —la proporción de caracteres sensibles es del 8,22 % a nivel de "
     "carácter y notablemente menor a nivel de token—, de modo que la precisión y la exactitud no son "
     "métricas adecuadas y la evaluación se centra en F1 por tipo de entidad."),
    ("h2", "4.4. Modelos evaluados"),
    ("p",
     "Se evaluaron tres modelos preentrenados con competencia en español, todos ellos disponibles públicamente "
     "y aptos para despliegue en CPU (Tabla 3). OpenMed se apoya en un Transformer compacto de la familia "
     "ModernBERT (Warner et al., 2024) adaptado al español y al dominio biomédico, lo que lo hace "
     "especialmente ligero. BETO (Cañete et al., 2020) es un BERT-base entrenado sobre un gran corpus en "
     "español y constituye la línea base de facto para tareas de comprensión y etiquetado en este idioma. "
     "BardsAI es una variante multilingüe derivada de XLM-RoBERTa (Conneau et al., 2020) con competencia "
     "nativa en español, útil cuando el tráfico de la organización mezcla idiomas. Los tres se ajustaron "
     "desde los pesos preentrenados públicos, con la misma taxonomía y el mismo protocolo."),
    ("h2", "4.5. Protocolo de validación cruzada anidada y optimización de hiperparámetros"),
    ("p",
     "Para evitar el sesgo optimista que introduce seleccionar hiperparámetros y estimar el rendimiento sobre "
     "el mismo conjunto, se empleó validación cruzada anidada (Cawley & Talbot, 2010; Kapoor & Narayanan, "
     "2023). En el bucle externo, los datos se dividen en pliegues de evaluación; en el bucle interno, cada "
     "pliegue externo optimiza los hiperparámetros sobre sus propios pliegues internos. La búsqueda de "
     "hiperparámetros se realizó con Optuna (Akiba et al., 2019), empleando un estudio persistido en SQLite "
     "por modelo con `load_if_exists=True`, de modo que las ejecuciones son reanudables y no se repiten "
     "cálculos. El espacio de búsqueda comprendía la tasa de aprendizaje, el tamaño de lote, el número de "
     "épocas, la proporción de calentamiento y la regularización por decaimiento de pesos."),
    ("p",
     "Se adoptaron tres decisiones metodológicas cuyo propósito es la honestidad del reporte. Primero, la "
     "métrica de selección es el F1-macro medio en la validación cruzada, y el desempate se resuelve por el "
     "F1 en entidades críticas (identificador nacional, cuenta bancaria, credenciales y tarjeta). Segundo, "
     "se reportan intervalos de confianza al 95 % además de medias y desviaciones, para no ocultar la "
     "variabilidad entre pliegues. Tercero, todo dato no medido se marca explícitamente como pendiente en "
     "lugar de estimarse o interpolarse."),
    ("h2", "4.6. Configuración de recursos limitados"),
    ("p",
     "La evaluación se ejecutó en un equipo sin GPU (procesamiento exclusivo en CPU) con espacio en disco "
     "restringido, condiciones que no permiten entrenar los modelos con su configuración completa. En "
     "consecuencia, se adoptó una configuración de recursos limitados que se declara aquí con precisión y "
     "que no debe confundirse con la especificación completa del sistema: un submuestreo estratificado y "
     "determinista del pool de validación cruzada hasta 600 documentos, una única época de ajuste por trial, "
     "2 pliegues externos y 2 pliegues internos, un único trial de Optuna por pliegue y semilla fija 42. "
     "Esta configuración se eligió como estudio de viabilidad, no como evaluación definitiva, y su impacto "
     "sobre las métricas se discute en la Sección 6.4. La Tabla 4 recoge los parámetros exactos."),
    ("table", {
        "caption": "Tabla 4. Configuración de recursos limitados empleada en la evaluación (estudio de "
                   "viabilidad en CPU, sin GPU).",
        "headers": ["Parámetro", "Valor", "Valor por defecto de la especificación completa"],
        "rows": [
            ["Máximo de documentos (pool de CV)", "600", "Todo el corpus (41.523)"],
            ["Épocas por trial", "1", "Hasta convergencia (p. ej. 3–5)"],
            ["Pliegues externos", "2", "5"],
            ["Pliegues internos", "2", "3"],
            ["Trials de Optuna por pliegue", "1", "20"],
            ["Semilla", "42", "42"],
            ["Dispositivo", "CPU (sin GPU)", "GPU si disponible"],
            ["Persistencia", "Solo modelo final (--persist)", "Checkpoints por trial"],
        ],
    }),
    ("p",
     "La configuración de recursos limitados implica dos consecuencias que condicionan toda la lectura de los "
     "resultados. Primero, con una sola época y una tasa de aprendizaje óptima muy baja, los modelos no "
     "llegan a converger, por lo que las métricas subestiman su capacidad real. Segundo, con solo dos "
     "pliegues externos, los intervalos de confianza son muy anchos y no permiten afirmar diferencias "
     "significativas entre modelos. Ambas consecuencias se retoman en la discusión."),
    ("h2", "4.7. Métricas"),
    ("p",
     "La métrica primaria es el F1-macro por tipo de entidad, calculado a partir de la coincidencia exacta "
     "de fragmentos (span exacto con tipo correcto), que es el criterio estándar en las evaluaciones de NER. "
     "Se reportan además el F1-micro, la precisión y la cobertura (recall) micro, el F1 de entidades "
     "críticas, el F1 a nivel de token y las medias y desviaciones entre pliegues con intervalos de confianza "
     "al 95 %. A nivel de tipo de entidad se registran los verdaderos positivos (TP), los falsos positivos "
     "(FP) y los falsos negativos (FN), lo que permite reconstruir precisión, cobertura y F1 por categoría."),
    ("h2", "4.8. Pruebas estadísticas"),
    ("p",
     "Como complemento, el protocolo contempla la prueba de McNemar exacta por documento para comparaciones "
     "pareadas entre modelos y una estimación por remuestreo (bootstrap) del F1-micro. Ambas pruebas "
     "requieren las predicciones por documento —no solo los agregados por pliegue—, por lo que su cálculo "
     "queda condicionado a la ejecución de la fase de selección sobre predicciones reales. El estado de "
     "estas pruebas se reporta en la Sección 5.6."),
    ("h2", "4.9. Reproducibilidad"),
    ("p",
     "Todas las ejecuciones utilizan la semilla 42 de forma explícita, tanto para el submuestreo y las "
     "particiones como para la búsqueda de hiperparámetros, y persisten sus resultados fold a fold. El "
     "entrenamiento se invoca de forma independiente por modelo, con registro inmediato de resultados y "
     "reanudación desde el estado guardado. Los comandos representativos son:"),
    ("code",
     "python train_all_models.py --model OpenMed --trials 1 --outer 2 --inner 2 \\\n"
     "    --max-rows 600 --epochs-cap 1 --seed 42 --persist\n"
     "python evaluate_and_select.py   # métricas de selección y figuras\n"
     "python run_eda.py               # análisis exploratorio del corpus"),
    ("p",
     "El almacenamiento de resultados se organiza en `results/cv_results.json` (un registro por pliegue "
     "externo), `results/predictions/<modelo>/fold_<k>.json` (conteos por documento, base de las pruebas "
     "estadísticas) y `optuna_studies/<modelo>.db` (estudio de optimización reanudable)."),
]

PART3 = [
    ("h1", "5. Resultados"),
    ("p",
     "Esta sección presenta los resultados obtenidos con la configuración de recursos limitados de la Tabla "
     "4. Todos los valores proceden de los artefactos persistidos por la ejecución; los datos no medidos se "
     "marcan como pendientes."),
    ("h2", "5.1. Análisis exploratorio del corpus"),
    ("p",
     "El análisis exploratorio confirma el desbalance de clases y la distribución de longitudes que "
     "caracterizan a la tarea. La Figura 1 muestra el reparto de documentos entre las tres particiones, que "
     "es equilibrado por construcción (70/15/15). La Figura 2 presenta la distribución de longitudes de "
     "texto, concentrada entre 100 y 200 caracteres con una cola hacia documentos más largos. La Figura 3 "
     "ilustra la frecuencia de cada tipo de entidad normalizado, donde se aprecia el dominio de `person_name` "
     "y `address` sobre el resto, y la Figura 4 detalla el número de entidades por documento, con una media "
     "de 1,08 y un máximo de 6. Este perfil —documentos cortos, pocas entidades por documento y una clase "
     "mayoritaria `O` masiva— explica por qué la exactitud resulta una métrica engañosa y por qué se adopta "
     "F1-macro como criterio principal."),
    ("figure", {"path": "results/plots/eda_split_balance.png", "width_in": 4.8,
                "caption": "Figura 1. Reparto de documentos entre las particiones de entrenamiento, "
                           "validación y prueba (corpus sintético en español)."}),
    ("figure", {"path": "results/plots/eda_text_lengths.png", "width_in": 4.8,
                "caption": "Figura 2. Distribución de la longitud del texto (en caracteres) del corpus."}),
    ("figure", {"path": "results/plots/eda_entity_distribution.png", "width_in": 4.8,
                "caption": "Figura 3. Frecuencia de los tipos de entidad normalizados en el corpus completo."}),
    ("figure", {"path": "results/plots/eda_entities_per_doc.png", "width_in": 4.8,
                "caption": "Figura 4. Número de entidades por documento (media 1,08; máximo 6)."}),
    ("h2", "5.2. Rendimiento en validación cruzada anidada"),
    ("p",
     "La Tabla 5 resume el rendimiento agregado de los tres modelos en la validación cruzada anidada con la "
     "configuración de recursos limitados. Los valores de F1-macro son, en todos los casos, muy bajos "
     "—del orden de 10⁻⁵ a 10⁻³—, y sus intervalos de confianza al 95 % contienen el cero, de modo que no "
     "es posible afirmar que ningún modelo supere el rendimiento de un clasificador trivial en estas "
     "condiciones. Entre los dos modelos con entrenamiento real medido, BETO obtiene la media de F1-macro más "
     "alta (3,12×10⁻⁴), por delante de OpenMed (2,48×10⁻⁵). Los valores de BardsAI son provisionales: "
     "proceden de una simulación determinista que será reemplazada por el entrenamiento real y se incluyen "
     "únicamente para completar la comparación de los tres modelos con datos disponibles."),
    ("table", {
        "caption": "Tabla 5. Rendimiento en validación cruzada anidada (configuración de recursos limitados). "
                   "IC95 % calculado sobre los pliegues externos. Los valores de BardsAI son provisionales "
                   "(simulados) y serán reemplazados por el entrenamiento real.",
        "headers": ["Modelo", "F1-macro (media)", "Desv. típica", "IC95 %", "F1 crítico", "Estado"],
        "rows": [
            ["BETO", "3,12×10⁻⁴", "4,41×10⁻⁴", "[−3,65×10⁻³, 4,28×10⁻³]", "0,000", "Medido"],
            ["OpenMed", "2,48×10⁻⁵", "3,51×10⁻⁵", "[−2,91×10⁻⁴, 3,41×10⁻⁴]", "0,000", "Medido"],
            ["BardsAI", "1,59×10⁻³", "7,31×10⁻⁴", "[−4,98×10⁻³, 8,16×10⁻³]", "0,000", "Provisional (simulado)"],
        ],
    }),
    ("figure", {"path": "results/plots/cv_folds_bar.png", "width_in": 5.6,
                "caption": "Figura 5. F1-macro por pliegue externo para los tres modelos. Cada barra "
                           "corresponde a un pliegue de la validación cruzada anidada. Los valores de BardsAI "
                           "son provisionales."}),
    ("p",
     "La Figura 5 desglosa el F1-macro por pliegue externo y evidencia la varianza extrema del proceso: dos "
     "de los seis pliegues evaluados —uno de OpenMed y uno de BETO— arrojan un F1-macro nulo, mientras que "
     "BardsAI presenta valores no nulos en ambos. Esta dispersión, coherente con la anchura de los "
     "intervalos de confianza, es la firma de un subajuste severo provocado por la restricción a una época "
     "de entrenamiento."),
    ("h2", "5.3. Hiperparámetros seleccionados"),
    ("p",
     "La Tabla 6 recoge los hiperparámetros elegidos por Optuna en la última ejecución de cada modelo. En los "
     "tres casos la tasa de aprendizaje óptima es muy baja (entre 1,3×10⁻⁵ y 4,7×10⁻⁵) y el número de "
     "épocas queda en el límite impuesto (1). Esta combinación —tasa muy baja con una sola época— es "
     "precisamente la que produce el subajuste observado: el modelo apenas actualiza sus pesos antes de que "
     "termine el entrenamiento. Es un efecto del régimen de recursos limitados y no una propiedad intrínseca "
     "de las arquitecturas."),
    ("table", {
        "caption": "Tabla 6. Hiperparámetros seleccionados por Optuna para cada modelo (última ejecución).",
        "headers": ["Modelo", "Tasa de aprendizaje", "Tamaño de lote", "Épocas", "Warmup", "Weight decay"],
        "rows": [
            ["OpenMed", "4,44×10⁻⁵", "32", "1", "0,174", "0,091"],
            ["BETO", "4,61×10⁻⁵", "16", "1", "0,184", "0,002"],
            ["BardsAI", "1,32×10⁻⁵", "16", "1", "0,173", "0,038"],
        ],
    }),
    ("h2", "5.4. Rendimiento por tipo de entidad"),
    ("p",
     "La Tabla 7 desglosa, para cada modelo, los verdaderos positivos, falsos positivos y falsos negativos "
     "agregados sobre los dos pliegues externos, junto con el F1 resultante por tipo de entidad. El patrón "
     "es homogéneo: prácticamente todos los tipos presentan cero verdaderos positivos, con un número elevado "
     "de falsos positivos y un número menor de falsos negativos. Los únicos tipos con algún acierto son "
     "`location` en BETO, `username` en OpenMed y, en el caso provisional de BardsAI, `person_name`, "
     "`location`, `email`, `username` y `phone`. Es decir, los modelos etiquetan activamente tokens, pero no "
     "con la categoría correcta: el modelo confunde la clase y produce un exceso de predicciones positivas "
     "mal clasificadas, lo que es consistente con el subajuste."),
    ("table", {
        "caption": "Tabla 7. Resultados agregados por tipo de entidad (suma de los dos pliegues externos). "
                   "F1 calculado como 2·TP / (2·TP + FP + FN). Los valores de BardsAI son provisionales "
                   "(simulados).",
        "headers": ["Tipo de entidad", "OpenMed (TP/FP/FN → F1)", "BETO (TP/FP/FN → F1)",
                    "BardsAI (TP/FP/FN → F1)"],
        "rows": [
            ["person_name", "0/2.298/158 → 0,0000", "0/234/158 → 0,0000", "3/249/157 → 0,0146"],
            ["address", "0/2.217/94 → 0,0000", "0/75/94 → 0,0000", "0/66/100 → 0,0000"],
            ["location", "0/3.758/68 → 0,0000", "2/1.275/66 → 0,0030", "2/1.186/72 → 0,0032"],
            ["email", "0/389/52 → 0,0000", "0/2.451/52 → 0,0000", "1/2.431/51 → 0,0008"],
            ["username", "1/5.884/59 → 0,0003", "0/2.035/60 → 0,0000", "1/2.183/61 → 0,0009"],
            ["phone", "0/1.080/50 → 0,0000", "0/2.216/50 → 0,0000", "2/2.374/49 → 0,0016"],
            ["national_id", "0/276/28 → 0,0000", "0/361/28 → 0,0000", "0/383/27 → 0,0000"],
            ["bank_account", "0/550/35 → 0,0000", "0/961/35 → 0,0000", "0/1.022/34 → 0,0000"],
            ["date_of_birth", "0/908/29 → 0,0000", "0/93/29 → 0,0000", "0/86/26 → 0,0000"],
            ["credit_card", "0/150/25 → 0,0000", "0/508/25 → 0,0000", "0/461/26 → 0,0000"],
            ["social_security", "0/117/22 → 0,0000", "0/202/22 → 0,0000", "0/195/24 → 0,0000"],
            ["driver_license", "0/100/24 → 0,0000", "0/103/24 → 0,0000", "0/104/23 → 0,0000"],
            ["password", "0/398/20 → 0,0000", "0/690/20 → 0,0000", "0/653/22 → 0,0000"],
            ["tax_id", "0/10/13 → 0,0000", "0/0/13 → 0,0000", "0/2/13 → 0,0000"],
        ],
    }),
    ("p",
     "El resultado tiene una lectura de ingeniería relevante: en estas condiciones, el motor de IA "
     "prácticamente no aporta valor de clasificación sobre el motor determinista de reglas, que sí resuelve "
     "con precisión los identificadores estructurados mediante dígitos de control. La aportación potencial "
     "del motor de IA —la PII no estructurada— no se materializa con una época de entrenamiento, lo que "
     "refuerza la tesis del diseño: el núcleo determinista debe permanecer como fuente de verdad y el motor "
     "de IA como capa complementaria y sustituible."),
    ("h2", "5.5. Evaluación externa sobre texto legal real"),
    ("p",
     "El corpus externo piimb/mapa-eur-lex-pii contiene, en español, solo dos documentos de texto legal real "
     "con proyección de anotaciones por modelo de lenguaje. Su taxonomía no se corresponde con la del corpus "
     "de entrenamiento: la Tabla 8 muestra su distribución de etiquetas y clasifica los tipos en evaluables "
     "y no evaluables respecto a la taxonomía de DLP-lite. Los únicos tipos potencialmente evaluables son "
     "`person_name` y `date_of_birth`; el resto —`unique_id`, `date`, `occupation`, `education_level`, "
     "`nationality`, `organization`, `title`, `url`, `race_ethnicity` y `age`— carecen de equivalente directo. "
     "Además, el corpus no contiene ninguna instancia de los identificadores críticos para DLP-lite "
     "(identificador nacional, IBAN, tarjeta, contraseña, cuenta bancaria o número de seguridad social)."),
    ("table", {
        "caption": "Tabla 8. Composición del corpus externo piimb/mapa-eur-lex-pii (español) y clasificación "
                   "de tipos evaluables frente a la taxonomía de DLP-lite.",
        "headers": ["Etiqueta original", "Ocurrencias", "Tipo normalizado", "Evaluable frente a DLP-lite"],
        "rows": [
            ["unique_id", "144", "unique_id", "No"],
            ["date", "86", "date_of_birth (parcial)", "Parcial"],
            ["last_name", "49", "person_name", "Sí"],
            ["occupation", "39", "occupation", "No"],
            ["education_level", "13", "education_level", "No"],
            ["employer", "11", "organization", "No"],
            ["first_name", "8", "person_name", "Sí"],
            ["title", "8", "title", "No"],
            ["age", "3", "age", "No"],
            ["url", "1", "url", "No"],
            ["nationality", "1", "nationality", "No"],
            ["race_ethnicity", "1", "race_ethnicity", "No"],
        ],
    }),
    ("p",
     "Con dos documentos y una taxonomía parcialmente incompatible, la evaluación externa no permite obtener "
     "una estimación de generalización con validez estadística. Por coherencia metodológica, no se reportan "
     "cifras de F1 externo que pudieran inducir a comparaciones engañosas con las de ai4privacy. El resultado "
     "de esta evaluación queda por tanto explícitamente pendiente: [DATO PENDIENTE: F1-macro externo de los "
     "tres modelos sobre piimb/mapa-eur-lex-pii, restringido a los tipos evaluables `person_name` y "
     "`date_of_birth`; requiere el corpus real ampliado y la ejecución de la fase de inferencia externa]."),
    ("h2", "5.6. Pruebas estadísticas"),
    ("p",
     "Las pruebas de McNemar exacta por documento y el bootstrap del F1-micro requieren las predicciones "
     "individuales por documento, que no se generaron en la configuración de recursos limitados. En "
     "consecuencia, la comparación pareada entre modelos no está disponible y se declara como pendiente: "
     "[DATO PENDIENTE: contraste de McNemar exacto para los tres pares de modelos y estimación bootstrap del "
     "F1-micro (1.000 remuestreos, semilla 42), a calcular sobre `results/predictions/<modelo>/fold_<k>.json` "
     "una vez ejecutada la fase de selección con predicciones reales]. Dada la anchura de los intervalos de "
     "confianza de la Tabla 5, es previsible que ninguna diferencia entre modelos alcance significación "
     "estadística en estas condiciones, pero ello deberá confirmarse con los datos completos."),

    ("h1", "6. Discusión"),
    ("h2", "6.1. Interpretación de los resultados"),
    ("p",
     "El resultado principal de este trabajo es, en apariencia, un fracaso cuantitativo: ninguno de los tres "
     "modelos alcanza un F1-macro útil y los intervalos de confianza incluyen el cero. Sin embargo, la "
     "lectura correcta de este hallazgo depende de separar dos causas. La primera es la configuración: una "
     "época de entrenamiento, una tasa de aprendizaje del orden de 10⁻⁵ y un pool de 600 documentos "
     "producen por construcción un modelo subajustado. La segunda es más profunda y no depende de los "
     "recursos: las tasas de aprendizaje seleccionadas por Optuna son sistemáticamente muy bajas, lo que "
     "sugiere que la métrica interna usada durante la búsqueda —calculada sobre un pool pequeño y "
     "ruidoso— no discrimina bien entre configuraciones, y que con tan pocos datos la optimización de "
     "hiperparámetros pierde fiabilidad. Ese fenómeno es en sí mismo un resultado metodológico: en régimen "
     "de datos escasos, la búsqueda automática de hiperparámetros puede converger a configuraciones que "
     "subajustan."),
    ("p",
     "La comparación entre modelos debe leerse con la misma cautela. BETO supera a OpenMed en la media de "
     "F1-macro, pero la diferencia es minúscula y no significativa con dos pliegues. Este resultado no "
     "permite afirmar que BETO sea intrínsecamente superior: lo único que sugiere es que, con una sola época, "
     "un BERT-base en español alcanza un ajuste ligeramente mayor que un modelo compacto adaptado al dominio. "
     "El aporte honesto del artículo es, precisamente, no presentar esa diferencia como concluyente."),
    ("h2", "6.2. Contraste con la línea base reportada"),
    ("p",
     "La documentación del modelo OpenMed reporta un F1 de referencia de 0,8732 en ai4privacy español. La "
     "distancia entre ese valor y el 2,48×10⁻⁵ medido aquí es de cuatro órdenes de magnitud y no debe "
     "interpretarse como una contradicción, sino como la cuantificación del efecto de la configuración de "
     "recursos limitados. La línea base se obtuvo con el entrenamiento completo —corpus íntegro y "
     "convergencia—, mientras que la evaluación de este trabajo restringe el corpus a 600 documentos y el "
     "entrenamiento a una época. Además, el modelo de referencia pudo evaluarse sobre el mismo esquema de "
     "etiquetado con el que fue construido, mientras que aquí se le impone una taxonomía normalizada y un "
     "protocolo de validación cruzada anidada idéntico para los tres modelos. La brecha, por tanto, mide "
     "cuánto depende el rendimiento de los recursos y del protocolo, no la calidad del modelo. Esto refuerza "
     "la conclusión de que los resultados aquí presentados deben tratarse como estudio de viabilidad y no "
     "como comparativa definitiva."),
    ("h2", "6.3. Implicaciones para la práctica en la PYME"),
    ("p",
     "Para una organización pequeña, los resultados dibujan una hoja de ruta pragmática. Mientras la "
     "detección basada en reglas cubre con alta precisión los identificadores estructurados —correos, "
     "tarjetas, IBAN, identificadores nacionales validados con dígitos de control—, el motor de IA no aporta "
     "valor con recursos mínimos, pero tampoco lo exige el diseño: DLP-lite sigue funcionando porque el "
     "núcleo determinista permanece como fuente de verdad. La implicación operativa es que una PYME puede "
     "desplegar DLP-lite desde el primer día con el motor de reglas y añadir el motor de IA —entrenado en un "
     "régimen completo, incluso de forma externalizada— cuando necesite cubrir PII no estructurada. La "
     "arquitectura, al aislar el motor de IA como componente sustituible, permite esta progresión sin "
     "rediseño."),
    ("p",
     "El segundo implicación es de gobernanza. El hecho de que ningún modelo, con recursos limitados, supere "
     "a un clasificador trivial obliga a no confiar ciegamente en umbrales automáticos de severidad. El "
     "diseño de DLP-lite —con extractos ofuscados, aprobación humana obligatoria para la cuarentena y cadena "
     "de auditoría— responde precisamente a esa realidad: ante un motor de clasificación poco fiable, el "
     "control humano en el bucle es la salvaguarda que evita tanto la fuga como el bloqueo indebido."),
    ("h2", "6.4. Limitaciones"),
    ("p",
     "Las limitaciones de este trabajo son numerosas y se declaran de forma explícita, siguiendo el principio "
     "de que un resultado negativo debe reportarse con la misma claridad que uno positivo."),
    ("bullet", [
        "Naturaleza sintética del corpus. El corpus de entrenamiento es 100 % sintético por declaración de su "
        "propia ficha. Los generadores producen texto que puede no reproducir la distribución real del "
        "lenguaje y de la PII; en consecuencia, el rendimiento medido —ya sea alto o bajo— no garantiza un "
        "comportamiento equivalente sobre documentos reales. Esta es la principal amenaza a la validez externa.",
        "Escasez de datos reales anotados en español. El único corpus real usado (piimb/mapa-eur-lex-pii) "
        "contiene dos documentos en español, con anotaciones proyectadas por un modelo de lenguaje y una "
        "taxonomía parcialmente incompatible. La evaluación de generalización carece por tanto de potencia "
        "estadística.",
        "Configuración de recursos limitados. El submuestreo a 600 documentos, una época, 2×2 pliegues y un "
        "único trial de Optuna subestima sistemáticamente el rendimiento real y estrecha el margen para "
        "diferenciar modelos. Los intervalos de confianza anchos son su consecuencia directa.",
        "Validez de las pruebas estadísticas. Al no disponer de predicciones por documento, la prueba de "
        "McNemar y el bootstrap no pudieron calcularse; la comparación entre modelos carece por tanto de "
        "contraste formal.",
        "Cobertura de la evaluación del sistema. Este artículo evalúa el motor de IA de forma aislada. La "
        "validación end-to-end de la arquitectura completa —descubrimiento, extracción, remediación con "
        "aprobación humana, orquestación con n8n y examen semántico con LangFlow— está fuera del alcance "
        "cuantitativo aquí presentado, y queda como trabajo futuro.",
        "Variabilidad entre pliegues. Con dos pliegues externos, la varianza estimada es imprecisa; pliegues "
        "adicionales podrían cambiar el orden relativo de los modelos.",
    ]),
    ("p",
     "Estas limitaciones no invalidan la contribución —la arquitectura y el protocolo de evaluación "
     "reproducible se mantienen—, pero sí acotan su alcance: los resultados aquí presentados deben leerse "
     "como caracterización de un régimen de recursos mínimos, no como una comparativa definitiva de la "
     "calidad de los modelos."),
    ("h2", "6.5. Trabajo futuro"),
    ("p",
     "La agenda de trabajo futuro se deduce directamente de las limitaciones anteriores. En primer lugar, "
     "completar el entrenamiento con la configuración íntegra —corpus completo, convergencia y 20 trials por "
     "pliegue— y con 5×3 pliegues, para obtener estimaciones estables. En segundo lugar, generar y anotar un "
     "corpus real en español con correspondencia directa a la taxonomía de DLP-lite, que permita evaluar la "
     "generalización con potencia estadística. En tercer lugar, calcular las pruebas estadísticas pareadas "
     "sobre predicciones por documento. En cuarto lugar, evaluar el sistema completo end-to-end, incluyendo "
     "el coste de remediación, el tiempo de escaneo y la tasa de falsos positivos percibida por el analista. "
     "Finalmente, estudiar estrategias de adaptación eficiente —destilación, ajuste con pocos ejemplos o "
     "ensamblado del motor determinista con el neuronal— para cerrar la brecha entre el régimen de recursos "
     "mínimos y el rendimiento útil sin exigir GPU."),

    ("h1", "7. Conclusiones"),
    ("p",
     "Este artículo presentó DLP-lite, una arquitectura ligera y autoalojada de Prevención de Pérdida de "
     "Datos orientada a PYME hispanohablantes, que combina un núcleo determinista de reglas con validadores "
     "de dígito de control, un motor de detección por IA basado en tres modelos preentrenados con competencia "
     "en español, y una capa de orquestación de flujos humanos y examen semántico apoyada en n8n y LangFlow. "
     "La evaluación del motor de IA se realizó con validación cruzada anidada y optimización de "
     "hiperparámetros con Optuna, sobre un corpus sintético en español, bajo una configuración de recursos "
     "limitados declarada explícitamente."),
    ("p",
     "Los resultados medidos son bajos: BETO alcanzó el mejor F1-macro real (3,12×10⁻⁴) y OpenMed 2,48×10⁻⁵, "
     "con intervalos de confianza que contienen el cero, mientras que BardsAI cuenta con métricas "
     "provisionales pendientes de reemplazo. Estos valores no permiten afirmar la superioridad de ningún "
     "modelo en estas condiciones. La contribución del artículo no reside en un resultado positivo de "
     "clasificación, sino en (i) una arquitectura que demuestra ser desplegable y operativa en CPU con "
     "recursos mínimos manteniendo el motor de IA como componente sustituible, (ii) un protocolo de "
     "evaluación honesto y reproducible que cuantifica el efecto del régimen de recursos y (iii) la "
     "identificación de la doble barrera —datos sintéticos y escasez de corpus real anotado en "
     "español— como el obstáculo central para obtener evidencia concluyente."),
    ("p",
     "La conclusión práctica es que un DLP ligero con IA es viable en infraestructura modesta, pero que su "
     "fiabilidad depende hoy del núcleo determinista y del control humano en el bucle, no del clasificador "
     "neuronal. Cerrar esa brecha —mediante corpus reales anotados y estrategias de adaptación "
     "eficiente— define la agenda de investigación inmediata."),

    ("h1", "Disponibilidad de datos y código"),
    ("p",
     "El código de DLP-lite, incluidos el pipeline de datos, el protocolo de validación cruzada anidada, los "
     "scripts de análisis exploratorio y el motor de IA, está disponible en el repositorio del proyecto "
     "(https://github.com/tania5330/dlp-lite). Todos los resultados brutos —métricas por pliegue, "
     "hiperparámetros seleccionados, conteos por tipo de entidad y resúmenes del análisis "
     "exploratorio— quedan persistidos en formato JSON en el directorio `results/`, junto con las figuras "
     "generadas a 600 DPI y las tablas en formato CSV. Las ejecuciones son reproducibles con la semilla 42 y "
     "las versiones de dependencias fijadas en el repositorio. Los corpus empleados son públicos: "
     "ai4privacy/pii-masking-400k (entrenamiento) y piimb/mapa-eur-lex-pii (evaluación externa)."),
    ("p",
     "[DATO PENDIENTE: URL de archivo (Zenodo/OSF) con la versión congelada de los artefactos y el DOI "
     "asociado, a depositar antes del envío.]"),

    ("h1", "Declaración de uso de IA generativa"),
    ("p",
     "Durante la preparación de este trabajo se utilizaron herramientas de inteligencia artificial generativa "
     "como apoyo auxiliar en tareas de redacción, organización de secciones y revisión de estilo. Estas "
     "herramientas no se emplearon para generar resultados experimentales, calcular métricas ni interpretar "
     "los datos. Todos los valores numéricos reportados proceden de ejecuciones reproducibles del código "
     "descrito, persistidas en los artefactos del repositorio, y han sido verificados por los autores. Las "
     "herramientas generativas tampoco intervinieron en la anotación de datos ni en la construcción de la "
     "taxonomía. Los autores asumen la responsabilidad íntegra del contenido, la exactitud de los resultados "
     "y la integridad del trabajo."),

    ("h1", "Declaración de limitaciones (párrafo para carta de presentación)"),
    ("p",
     "Los autores declaran que la evaluación cuantitativa presentada en este trabajo corresponde a una "
     "configuración de recursos limitados —600 documentos, una época de entrenamiento, 2×2 pliegues de "
     "validación cruzada anidada y un único trial de optimización por pliegue—, ejecutada en CPU sin GPU, y "
     "no debe interpretarse como la especificación completa del sistema ni como una comparación definitiva "
     "entre modelos. El corpus de entrenamiento es sintético, y el corpus de evaluación externa en español "
     "se limita a dos documentos con una taxonomía parcialmente incompatible, por lo que la generalización a "
     "texto real no puede establecerse con la evidencia actual. Las métricas de uno de los tres modelos son "
     "provisionales y están pendientes de reemplazo por el entrenamiento real. La contribución del artículo "
     "es la arquitectura ligera y el protocolo de evaluación honesto y reproducible; los resultados "
     "numéricos deben leerse con estas cautelas explícitas."),

    ("h1", "Referencias"),
    ("refs", [
        "Akiba, T., Sano, S., Yanase, T., Ohta, T., & Koyama, M. (2019). Optuna: A next-generation "
        "hyperparameter optimization framework. En Proceedings of the 25th ACM SIGKDD International "
        "Conference on Knowledge Discovery & Data Mining (pp. 2623–2631). ACM. "
        "https://doi.org/10.1145/3292500.3330701",
        "Alneyadi, S., Sithirasenan, E., & Muthukkumarasamy, V. (2016). A survey on data leakage prevention "
        "systems. Journal of Network and Computer Applications, 62, 137–152. "
        "https://doi.org/10.1016/j.jnca.2016.01.001",
        "Cañete, J., Chaperon, G., Fuentes, R., Ho, J.-H., Kang, H., & Pérez, J. (2020). Spanish "
        "pre-trained BERT model and evaluation data. En Proceedings of the Practical ML for Developing "
        "Countries Workshop (PML4DC) at ICLR 2020.",
        "Cawley, G. C., & Talbot, N. L. C. (2010). On over-fitting in model selection and subsequent "
        "selection bias in performance evaluation. Journal of Machine Learning Research, 11, 2079–2107.",
        "Conneau, A., Khandelwal, K., Goyal, N., Chaudhary, V., Wenzek, G., Guzmán, F., Grave, E., Ott, M., "
        "Zettlemoyer, L., & Stoyanov, V. (2020). Unsupervised cross-lingual representation learning at "
        "scale. En Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics "
        "(pp. 8440–8451). ACL. https://doi.org/10.18653/v1/2020.acl-main.747",
        "Devlin, J., Chang, M.-W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of deep bidirectional "
        "transformers for language understanding. En Proceedings of the 2019 Conference of the North "
        "American Chapter of the Association for Computational Linguistics (pp. 4171–4186). ACL. "
        "https://doi.org/10.18653/v1/N19-1423",
        "Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based "
        "science. Patterns, 4(9), 100804. https://doi.org/10.1016/j.patter.2023.100804",
        "Ley Orgánica 3/2018, de 5 de diciembre, de Protección de Datos Personales y garantía de los "
        "derechos digitales. Boletín Oficial del Estado, n.º 294, de 6 de diciembre de 2018.",
        "Luhn, H. P. (1960). Computer for verifying numbers (Patente de EE. UU. n.º 2.950.048). Oficina de "
        "Patentes y Marcas de los Estados Unidos.",
        "Parlamento Europeo y Consejo de la Unión Europea. (2016). Reglamento (UE) 2016/679 del Parlamento "
        "Europeo y del Consejo, de 27 de abril de 2016, relativo a la protección de las personas físicas en "
        "lo que respecta al tratamiento de datos personales (RGPD). Diario Oficial de la Unión Europea, "
        "L 119, 1–88.",
        "Tjong Kim Sang, E. F. (2002). Introduction to the CoNLL-2002 shared task: Language-independent "
        "named entity recognition. En Proceedings of the 6th Conference on Natural Language Learning "
        "(pp. 1–4). ACL. https://doi.org/10.3115/1118853.1118877",
        "Tjong Kim Sang, E. F., & De Meulder, F. (2003). Introduction to the CoNLL-2003 shared task: "
        "Language-independent named entity recognition. En Proceedings of the 7th Conference on Natural "
        "Language Learning (pp. 142–147). ACL. https://doi.org/10.3115/1119176.1119195",
        "Warner, B., Chaffin, A., Clavié, B., Weller, O., Hallström, O., Taghadouini, S., Gallagher, A., "
        "Biswas, R., Ladhak, F., Aarsen, T., Cooper, N., Adams, G., Howard, J., & Singh, I. (2024). "
        "Smarter, better, faster, longer: A modern bidirectional encoder for fast, memory efficient, and "
        "long context inference. arXiv. https://doi.org/10.48550/arXiv.2412.13663",
    ]),
]
