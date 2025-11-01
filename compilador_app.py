import enum
import re
from typing import List, Optional, Dict
from flask import Flask, request, jsonify, Response
from flask_cors import CORS # <-- Importar

app = Flask(__name__)
CORS(app) # <-- Añadir esta línea

# ===============================
# ENUMERACIONES Y NODOS
# ===============================

class TipoToken(enum.Enum):
    DOCUMENTO_INICIO = 1
    DOCUMENTO_FIN = 2
    CONFIGURAR = 3
    SECCION = 4
    SUBSECCION = 5
    SUBSUBSECCION = 6
    CAPITULO = 7
    NEGRITA = 8
    CURSIVA = 9
    SUBRAYADO = 10
    PARRAFO = 11
    TACHADO = 12
    LISTA_SIMPLE = 13
    LISTA_NUMERADA = 14
    ELEMENTO = 15
    FIN_LISTA = 16
    ECUACION = 17
    FORMULA = 18
    TABLA = 19
    FILA = 20
    COLUMNA = 21
    FIN_TABLA = 22
    FIGURA = 23
    LEYENDA = 24
    REFERENCIA = 25
    TITULO = 26
    AUTOR = 27
    FECHA = 28
    CENTRAR = 29
    IZQUIERDA = 30
    DERECHA = 31
    JUSTIFICAR = 32
    SALTO_LINEA = 33
    SALTO_PAGINA = 34
    NUEVA_PAGINA = 35
    PARENTESIS_IZQ = 36
    PARENTESIS_DER = 37
    LLAVE_IZQ = 38
    LLAVE_DER = 39
    CORCHETE_IZQ = 40
    CORCHETE_DER = 41
    COMA = 42
    PUNTO_COMA = 43
    IGUAL = 44
    PORCENTAJE = 45
    DOLAR = 46
    AMPERSAND = 47
    IDENTIFICADOR = 48
    CADENA = 49
    NUMERO = 50
    TEXTO_SIMPLE = 51
    FIN_ARCHIVO = 52

class Token:
    def __init__(self, tipo: TipoToken, valor: str, linea: int, columna: int):
        self.tipo = tipo
        self.valor = valor
        self.linea = linea
        self.columna = columna

    def __repr__(self) -> str:
        return f"{self.tipo.name}('{self.valor}')"

# --- Nodos del AST ---

class NodoAST:
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}>"

class NodoDocumento(NodoAST):
    def __init__(self):
        self.hijos: List[NodoAST] = []

    def __repr__(self) -> str:
        return f"Documento({len(self.hijos)} hijos)"

class NodoConfiguracion(NodoAST):
    def __init__(self, clave: str, valor: str):
        self.clave = clave
        self.valor = valor

    def __repr__(self) -> str:
        return f"Configurar({self.clave} = {self.valor})"

class NodoSeccion(NodoAST):
    def __init__(self, nivel: str, titulo: str):
        self.nivel = nivel
        self.titulo = titulo

    def __repr__(self) -> str:
        return f"{self.nivel.capitalize()}('{self.titulo}')"

class NodoTexto(NodoAST):
    def __init__(self, contenido: str, estilo: str = "normal", alineacion: str = "justificar"):
        self.contenido = contenido
        self.estilo = estilo
        self.alineacion = alineacion

    def __repr__(self) -> str:
        return f"Texto[{self.estilo}]('{self.contenido[:20]}...')"

class NodoLista(NodoAST):
    def __init__(self, tipo: str):
        self.tipo = tipo
        self.elementos: List[NodoAST] = []

    def __repr__(self) -> str:
        return f"Lista[{self.tipo}]({len(self.elementos)} elementos)"

class NodoEcuacion(NodoAST):
    def __init__(self, contenido: str, tipo: str = "ecuacion"):
        self.contenido = contenido
        self.tipo = tipo

    def __repr__(self) -> str:
        return f"Ecuacion[{self.tipo}]({self.contenido})"

class NodoMetadatos(NodoAST):
    def __init__(self, tipo: str, contenido: str):
        self.tipo = tipo
        self.contenido = contenido

    def __repr__(self) -> str:
        return f"{self.tipo.capitalize()}('{self.contenido}')"

class NodoComando(NodoAST):
    def __init__(self, comando: str, contenido: str = ""):
        self.comando = comando
        self.contenido = contenido

    def __repr__(self) -> str:
        return f"Comando({self.comando})"

# ===============================
# TABLA DE SIMBOLOS
# ===============================

class Atributos:
    def __init__(self, lexema: str, token: int, tipo: str, valor: str, estado: str):
        self.lexema = lexema
        self.token = token
        self.tipo = tipo
        self.valor = valor
        self.estado = estado

    def __repr__(self) -> str:
        return f"Atributos(lexema={self.lexema}, token={self.token}, tipo={self.tipo}, valor={self.valor})"

class TablaSimbolos:
    def __init__(self):
        self.tabla: List[Atributos] = []

    def insertar(self, lex: str, tok: int, tip: str, val: str, est: str):
        attr = Atributos(lex, tok, tip, val, est)
        self.tabla.append(attr)

    def buscar_palabra_clave(self, lex: str) -> Optional[Atributos]:
        for item in self.tabla:
            if item.lexema == lex and item.tipo == "pclave":
                return item
        return None

    def mostrar(self):
        print("\nTABLA DE SIMBOLOS:")
        print("==================")
        for item in self.tabla:
            print(item)

# ===============================
# ANALIZADOR LEXICO
# ===============================

class AnalizadorLexico:
    def __init__(self, entrada: str):
        self.entrada = entrada
        self.posicion = 0
        self.linea = 1
        self.columna = 1
        self.tabla_simbolos = TablaSimbolos()
        self._inicializar_palabras_clave()

        self.SIMBOLOS_SIMPLES = {
            '(': TipoToken.PARENTESIS_IZQ,
            ')': TipoToken.PARENTESIS_DER,
            '{': TipoToken.LLAVE_IZQ,
            '}': TipoToken.LLAVE_DER,
            '[': TipoToken.CORCHETE_IZQ,
            ']': TipoToken.CORCHETE_DER,
            ',': TipoToken.COMA,
            ';': TipoToken.PUNTO_COMA,
            '=': TipoToken.IGUAL,
            '%': TipoToken.PORCENTAJE,
            '$': TipoToken.DOLAR,
            '&': TipoToken.AMPERSAND,
        }

    def _inicializar_palabras_clave(self):
        palabras = {
            "documento_inicio": TipoToken.DOCUMENTO_INICIO,
            "documento_fin": TipoToken.DOCUMENTO_FIN,
            "configurar": TipoToken.CONFIGURAR,
            "seccion": TipoToken.SECCION,
            "subseccion": TipoToken.SUBSECCION,
            "subsubseccion": TipoToken.SUBSUBSECCION,
            "capitulo": TipoToken.CAPITULO,
            "negrita": TipoToken.NEGRITA,
            "cursiva": TipoToken.CURSIVA,
            "subrayado": TipoToken.SUBRAYADO,
            "tachado": TipoToken.TACHADO,
            "parrafo": TipoToken.PARRAFO,
            "lista_simple": TipoToken.LISTA_SIMPLE,
            "lista_numerada": TipoToken.LISTA_NUMERADA,
            "elemento": TipoToken.ELEMENTO,
            "fin_lista": TipoToken.FIN_LISTA,
            "ecuacion": TipoToken.ECUACION,
            "formula": TipoToken.FORMULA,
            "titulo": TipoToken.TITULO,
            "autor": TipoToken.AUTOR,
            "fecha": TipoToken.FECHA,
            "salto_linea": TipoToken.SALTO_LINEA,
            "salto_pagina": TipoToken.SALTO_PAGINA,
            "nueva_pagina": TipoToken.NUEVA_PAGINA,
        }
        for lex, tipo in palabras.items():
            self.tabla_simbolos.insertar(lex, int(tipo.value), "pclave", "-", "-")
        
        for lex, tipo in self.SIMBOLOS_SIMPLES.items():
             self.tabla_simbolos.insertar(lex, int(tipo.value), "pclave", "-", "-")

    def _mirar_siguiente(self) -> Optional[str]:
        return self.entrada[self.posicion] if self.posicion < len(self.entrada) else None

    def _avanzar(self) -> Optional[str]:
        if self.posicion >= len(self.entrada):
            return None
        
        c = self.entrada[self.posicion]
        self.posicion += 1
        if c == '\n':
            self.linea += 1
            self.columna = 1
        else:
            self.columna += 1
        return c

    def _saltar_espacios(self):
        while (c := self._mirar_siguiente()) is not None and c.isspace() and c != '\n':
            self._avanzar()

    def _saltar_comentario(self):
        while (c := self._mirar_siguiente()) is not None and c != '\n':
            self._avanzar()

    def _leer_cadena(self) -> Token:
        self._avanzar()  # Omitir la comilla inicial
        valor = ""
        linea_inicio, col_inicio = self.linea, self.columna
        
        while (c := self._mirar_siguiente()) is not None and c != '"':
            if c == '\\':
                self._avanzar()  # Omitir la barra
                c_escape = self._avanzar()
                if c_escape == 'n': valor += '\n'
                elif c_escape == 't': valor += '\t'
                elif c_escape == '"': valor += '"'
                elif c_escape == '\\': valor += '\\'
                else: valor += f"\\{c_escape}"
            else:
                valor += self._avanzar()
        
        if self._mirar_siguiente() == '"':
            self._avanzar()
        else:
            raise SyntaxError(f"Cadena sin cerrar en línea {linea_inicio}")
            
        return Token(TipoToken.CADENA, valor, linea_inicio, col_inicio)

    def _leer_identificador(self) -> Token:
        valor = ""
        linea_inicio, col_inicio = self.linea, self.columna
        
        while (c := self._mirar_siguiente()) is not None and (c.isalnum() or c == '_'):
            valor += self._avanzar()
            
        valor_minusculas = valor.lower()
        attr = self.tabla_simbolos.buscar_palabra_clave(valor_minusculas)
        
        if attr:
            return Token(TipoToken(attr.token), valor, linea_inicio, col_inicio)
        
        self.tabla_simbolos.insertar(valor, int(TipoToken.IDENTIFICADOR.value), "identificador", "nulo", "no_asignado")
        return Token(TipoToken.IDENTIFICADOR, valor, linea_inicio, col_inicio)

    def _leer_numero(self) -> Token:
        valor = ""
        linea_inicio, col_inicio = self.linea, self.columna
        
        while (c := self._mirar_siguiente()) is not None and (c.isdigit() or c == '.'):
            valor += self._avanzar()
            
        self.tabla_simbolos.insertar(valor, int(TipoToken.NUMERO.value), "numero", valor, "asignado")
        return Token(TipoToken.NUMERO, valor, linea_inicio, col_inicio)

    def _leer_texto_simple(self) -> Token:
        valor = ""
        linea_inicio, col_inicio = self.linea, self.columna
        
        while (c := self._mirar_siguiente()) is not None and c not in (';', '\n'):
            if c.isalpha():
                pos_guardada = self.posicion
                linea_guardada, col_guardada = self.linea, self.columna
                
                posible_palabra_clave = ""
                while (c_int := self._mirar_siguiente()) is not None and (c_int.isalnum() or c_int == '_'):
                    posible_palabra_clave += self._avanzar()
                
                if self.tabla_simbolos.buscar_palabra_clave(posible_palabra_clave.lower()):
                    # Es una palabra clave, retroceder
                    self.posicion = pos_guardada
                    self.linea = linea_guardada
                    self.columna = col_guardada
                    break
                else:
                    valor += posible_palabra_clave
            else:
                valor += self._avanzar()

        valor = valor.rstrip()
        if valor:
            self.tabla_simbolos.insertar(valor, int(TipoToken.TEXTO_SIMPLE.value), "texto", valor, "asignado")
        
        return Token(TipoToken.TEXTO_SIMPLE, valor, linea_inicio, col_inicio)

    def analizar(self) -> List[Token]:
        tokens: List[Token] = []
        
        while (c := self._mirar_siguiente()) is not None:
            self._saltar_espacios()
            c = self._mirar_siguiente()
            
            if c is None: break
            
            linea_actual, col_actual = self.linea, self.columna
            
            if c == '"':
                tokens.append(self._leer_cadena())
            elif c.isalpha() or c == '_':
                tokens.append(self._leer_identificador())
            elif c.isdigit():
                tokens.append(self._leer_numero())
            elif c == '%':
                self._saltar_comentario()
            elif c in self.SIMBOLOS_SIMPLES:
                self._avanzar()
                tokens.append(Token(self.SIMBOLOS_SIMPLES[c], c, linea_actual, col_actual))
            elif c == '\n':
                self._avanzar()
            else:
                token_texto = self._leer_texto_simple()
                if token_texto.valor:
                    tokens.append(token_texto)
                elif self._mirar_siguiente() not in (None, ';', '\n'):
                     # Avanzar si leer_texto_simple no hizo nada para evitar bucle infinito
                     self._avanzar()

        tokens.append(Token(TipoToken.FIN_ARCHIVO, "", self.linea, self.columna))
        return tokens

# ===============================
# ANALIZADOR SINTACTICO (RECURSIVO DESCENDENTE)
# ===============================

class AnalizadorSintactico:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.actual = 0

    def _error_sintactico(self, esperado: str):
        token = self._mirar_siguiente()
        raise SyntaxError(f"Error Sintáctico en línea {token.linea}, col {token.columna}: "
                          f"Se esperaba '{esperado}', pero se encontró {token.tipo.name}")

    def _mirar_siguiente(self) -> Token:
        return self.tokens[self.actual]

    def _avanzar(self) -> Token:
        if not self._esta_al_final():
            self.actual += 1
        return self.tokens[self.actual - 1]

    def _esta_al_final(self) -> bool:
        return self._mirar_siguiente().tipo == TipoToken.FIN_ARCHIVO

    def _consumir(self, tipo: TipoToken) -> Token:
        token = self._mirar_siguiente()
        if token.tipo == tipo:
            return self._avanzar()
        self._error_sintactico(tipo.name)

    def _consumir_opcional_puntocoma(self):
        if self._mirar_siguiente().tipo == TipoToken.PUNTO_COMA:
            self._avanzar()

    def _parse_contenido_texto(self) -> str:
        """ Parsea ("cadena") o texto_simple """
        if self._mirar_siguiente().tipo == TipoToken.PARENTESIS_IZQ:
            self._consumir(TipoToken.PARENTESIS_IZQ)
            contenido = self._consumir(TipoToken.CADENA).valor
            self._consumir(TipoToken.PARENTESIS_DER)
        elif self._mirar_siguiente().tipo == TipoToken.TEXTO_SIMPLE:
            contenido = self._consumir(TipoToken.TEXTO_SIMPLE).valor
        else:
            self._error_sintactico("CADENA o TEXTO_SIMPLE")
        
        self._consumir_opcional_puntocoma()
        return contenido

    def parse(self) -> NodoDocumento:
        documento = NodoDocumento()
        self._consumir(TipoToken.DOCUMENTO_INICIO)
        self._consumir_opcional_puntocoma()
        
        while self._mirar_siguiente().tipo != TipoToken.DOCUMENTO_FIN and \
              not self._esta_al_final():
            documento.hijos.append(self._parse_declaracion())
            
        self._consumir(TipoToken.DOCUMENTO_FIN)
        self._consumir_opcional_puntocoma()
        
        return documento

    def _parse_declaracion(self) -> NodoAST:
        tipo_token = self._mirar_siguiente().tipo
        
        # --- Metadatos ---
        if tipo_token in (TipoToken.TITULO, TipoToken.AUTOR, TipoToken.FECHA):
            tipo_str = self._avanzar().valor.lower()
            contenido = self._parse_contenido_texto()
            return NodoMetadatos(tipo_str, contenido)

        # --- Configuración ---
        elif tipo_token == TipoToken.CONFIGURAR:
            self._avanzar()
            self._consumir(TipoToken.PARENTESIS_IZQ)
            clave = self._consumir(TipoToken.CADENA).valor
            self._consumir(TipoToken.COMA)
            valor = self._consumir(TipoToken.CADENA).valor
            self._consumir(TipoToken.PARENTESIS_DER)
            self._consumir_opcional_puntocoma()
            return NodoConfiguracion(clave, valor)

        # --- Secciones ---
        elif tipo_token in (TipoToken.SECCION, TipoToken.SUBSECCION, TipoToken.SUBSUBSECCION, TipoToken.CAPITULO):
            nivel = self._avanzar().valor.lower()
            titulo = self._parse_contenido_texto()
            return NodoSeccion(nivel, titulo)

        # --- Formato de Texto ---
        elif tipo_token in (TipoToken.PARRAFO, TipoToken.NEGRITA, TipoToken.CURSIVA, TipoToken.SUBRAYADO, TipoToken.TACHADO):
            estilo = self._avanzar().valor.lower()
            if estilo == "parrafo": estilo = "normal"
            contenido = self._parse_contenido_texto()
            return NodoTexto(contenido, estilo)
        
        # --- Listas ---
        elif tipo_token in (TipoToken.LISTA_SIMPLE, TipoToken.LISTA_NUMERADA):
            tipo_lista = "simple" if self._avanzar().tipo == TipoToken.LISTA_SIMPLE else "numerada"
            self._consumir_opcional_puntocoma()
            
            lista_nodo = NodoLista(tipo_lista)
            while self._mirar_siguiente().tipo != TipoToken.FIN_LISTA:
                lista_nodo.elementos.append(self._parse_declaracion())
            
            self._consumir(TipoToken.FIN_LISTA)
            self._consumir_opcional_puntocoma()
            return lista_nodo

        elif tipo_token == TipoToken.ELEMENTO:
            self._avanzar()
            contenido = self._parse_contenido_texto()
            # Un elemento de lista es solo un NodoTexto
            return NodoTexto(contenido, estilo="normal")
            
        # --- Ecuaciones ---
        elif tipo_token in (TipoToken.ECUACION, TipoToken.FORMULA):
            tipo_ecuacion = "ecuacion" if self._avanzar().tipo == TipoToken.ECUACION else "formula"
            contenido = self._parse_contenido_texto()
            return NodoEcuacion(contenido, tipo_ecuacion)

        # --- Comandos Simples ---
        elif tipo_token in (TipoToken.SALTO_LINEA, TipoToken.SALTO_PAGINA, TipoToken.NUEVA_PAGINA):
            comando = self._avanzar().valor.lower()
            self._consumir_opcional_puntocoma()
            return NodoComando(comando)

        else:
            token_actual = self._mirar_siguiente()
            raise SyntaxError(f"Declaración inesperada: {token_actual.tipo.name} "
                              f"en línea {token_actual.linea}, col {token_actual.columna}")

# ===============================
# GENERADOR DE LATEX
# ===============================

class GeneradorLatex:
    def __init__(self):
        self.salida: List[str] = []
        self.nivel_indentacion = 0
        self.configuraciones: Dict[str, str] = {}
        self.metadatos: Dict[str, str] = {}

    def _generar_nodo(self, nodo: NodoAST):
        if isinstance(nodo, NodoConfiguracion):
            self.configuraciones[nodo.clave] = nodo.valor
        elif isinstance(nodo, NodoMetadatos):
            self.metadatos[nodo.tipo] = nodo.contenido
        elif isinstance(nodo, NodoSeccion):
            self._generar_seccion(nodo)
        elif isinstance(nodo, NodoTexto):
            self._generar_texto(nodo)
        elif isinstance(nodo, NodoLista):
            self._generar_lista(nodo)
        elif isinstance(nodo, NodoEcuacion):
            self._generar_ecuacion(nodo)
        elif isinstance(nodo, NodoComando):
            self._generar_comando(nodo)

    def _generar_seccion(self, nodo: NodoSeccion):
        self.salida.append(f"\\{nodo.nivel}{{{nodo.titulo}}}\n")

    def _generar_texto(self, nodo: NodoTexto):
        contenido = nodo.contenido
        if nodo.estilo == "negrita":
            self.salida.append(f"\\textbf{{{contenido}}}\n\n")
        elif nodo.estilo == "cursiva":
            self.salida.append(f"\\textit{{{contenido}}}\n\n")
        elif nodo.estilo == "subrayado":
            self.salida.append(f"\\underline{{{contenido}}}\n\n")
        elif nodo.estilo == "tachado":
            # Requiere \usepackage{ulem}
            self.salida.append(f"\\sout{{{contenido}}}\n\n")
        else: # normal
            self.salida.append(f"{contenido}\n\n")

    def _generar_lista(self, nodo: NodoLista):
        tipo_env = "itemize" if nodo.tipo == "simple" else "enumerate"
        self.salida.append(f"\\begin{{{tipo_env}}}\n")
        
        for elemento in nodo.elementos:
            if isinstance(elemento, NodoTexto):
                self.salida.append(f"  \\item {elemento.contenido}\n")
            # Se podrían manejar listas anidadas aquí
        
        self.salida.append(f"\\end{{{tipo_env}}}\n\n")

    def _generar_ecuacion(self, nodo: NodoEcuacion):
        if nodo.tipo == "ecuacion":
            self.salida.append(f"\\begin{{equation}}\n  {nodo.contenido}\n\\end{{equation}}\n\n")
        else: # formula
            self.salida.append(f"${nodo.contenido}$\n\n")

    def _generar_comando(self, nodo: NodoComando):
        if nodo.comando == "salto_linea":
            self.salida.append("\\\\\n")
        elif nodo.comando == "salto_pagina":
            self.salida.append("\\pagebreak\n")
        elif nodo.comando == "nueva_pagina":
            self.salida.append("\\newpage\n")

    def _generar_preambulo(self):
        tipo_doc = self.configuraciones.get("tipo_documento", "article")
        self.salida.append(f"\\documentclass{{{tipo_doc}}}\n")
        
        if self.configuraciones.get("codificacion", "UTF-8").lower() == "utf-8":
             self.salida.append("\\usepackage[utf8]{inputenc}\n")
        
        if self.configuraciones.get("idioma") == "espanol":
            self.salida.append("\\usepackage[spanish]{babel}\n")
        
        # Paquetes estándar
        self.salida.append("\\usepackage{amsmath}\n") # Para ecuaciones
        self.salida.append("\\usepackage{amssymb}\n") # Para símbolos
        self.salida.append("\\usepackage{ulem}\n")  # Para tachado
        self.salida.append("\n")

        # Metadatos
        if "titulo" in self.metadatos:
            self.salida.append(f"\\title{{{self.metadatos['titulo']}}}\n")
        if "autor" in self.metadatos:
            self.salida.append(f"\\author{{{self.metadatos['autor']}}}\n")
        if "fecha" in self.metadatos:
            self.salida.append(f"\\date{{{self.metadatos['fecha']}}}\n")
        
        self.salida.append("\n")

    def generar(self, ast: NodoDocumento) -> str:
        self.salida = []
        self.configuraciones = {}
        self.metadatos = {}
        
        # Primera pasada: recolectar configuraciones y metadatos
        for hijo in ast.hijos:
            if isinstance(hijo, (NodoConfiguracion, NodoMetadatos)):
                self._generar_nodo(hijo)

        # Generar preámbulo
        self._generar_preambulo()
        
        # Inicio del documento
        self.salida.append("\\begin{document}\n\n")
        if self.metadatos:
             self.salida.append("\\maketitle\n\n")
             
        # Segunda pasada: generar contenido
        for hijo in ast.hijos:
            if not isinstance(hijo, (NodoConfiguracion, NodoMetadatos)):
                self._generar_nodo(hijo)
        
        # Fin del documento
        self.salida.append("\\end{document}\n")
        
        return "".join(self.salida)

# ===============================
# CLASE COMPILADORA PRINCIPAL
# ===============================

class Compilador:
    def __init__(self):
        pass

    def compilar(self, codigo_fuente: str) -> str:
        """
        Toma el código fuente .texes y devuelve el código LaTeX compilado.
        """
        try:
            # 1. Análisis Léxico
            lexer = AnalizadorLexico(codigo_fuente)
            tokens = lexer.analizar()
            
            # 2. Análisis Sintáctico (y construcción de AST)
            parser = AnalizadorSintactico(tokens)
            ast = parser.parse()
            
            # 3. Generación de Código
            generador = GeneradorLatex()
            codigo_latex = generador.generar(ast)
            
            return codigo_latex
            
        except Exception as e:
            # En una app real, querrías un manejo de errores más robusto
            print(f"Error de compilación: {e}")
            raise

# ===============================
# EJEMPLO DE USO (PARA FLASK)
# ===============================

# Este es el código de ejemplo que usarías en tu main.py o app.py
from flask import Flask, request, jsonify, Response

app = Flask(__name__)

# Instancia única del compilador
compilador = Compilador()

@app.route('/compilar', methods=['POST'])
def compilar_documento():
    """
    Endpoint de la API para compilar código .texes
    Espera un JSON con la clave "codigo"
    """
    if not request.is_json:
        return jsonify({"error": "La solicitud debe ser JSON"}), 400
        
    data = request.get_json()
    codigo_fuente = data.get('codigo')

    if not codigo_fuente:
        return jsonify({"error": "No se encontró la clave 'codigo' en el JSON"}), 400

    try:
        codigo_latex = compilador.compilar(codigo_fuente)
        
        # Devuelve el resultado como texto plano
        return Response(codigo_latex, mimetype='text/plain')
        
    except SyntaxError as e:
        return jsonify({"error": f"Error de sintaxis: {e}"}), 400
    except Exception as e:
        return jsonify({"error": f"Error interno del compilador: {e}"}), 500

if __name__ == '__main__':
    # Ejemplo de prueba local sin Flask
    
    codigo_ejemplo = """
    documento_inicio;

    titulo("Documento de Prueba");
    autor("Un Dev con Flask");
    configurar("idioma", "espanol");

    seccion("Introducción");
    parrafo "Este es un párrafo de prueba sin comillas.";
    negrita("Y esto es un texto en negrita.");

    subseccion("Lista de Tareas");
    lista_numerada;
        elemento("Convertir a Python");
        elemento("Crear API con Flask");
        elemento "Probar la compilación";
    fin_lista;
    
    seccion("Matemáticas");
    parrafo "Una fórmula en línea: formula $E = mc^2$ ;";
    ecuacion " \\sum_{i=1}^{n} i = \\frac{n(n+1)}{2} ";

    documento_fin;
    """
    
    print("--- INICIO CÓDIGO FUENTE (.texes) ---")
    print(codigo_ejemplo)
    print("-------------------------------------\n")
    
    try:
        compilador_local = Compilador()
        resultado_latex = compilador_local.compilar(codigo_ejemplo)
        
        print("--- INICIO RESULTADO LATEX (.tex) ---")
        print(resultado_latex)
        print("-------------------------------------\n")
        
        print("Para probar el servidor Flask, ejecuta:")
        print("flask --app tu_archivo.py run")
        
    except Exception as e:
        print(f"Error en la prueba local: {e}")
    
    # Para iniciar el servidor Flask (descomenta la siguiente línea)
    # app.run(debug=True)