# snmp_impressoras.py
"""
Cliente SNMP v2c para impressoras - Com AUTO-DESCOBERTA COMPLETA!
Funciona em Python 3.14+ sem dependências externas

Agora com:
✅ Auto-descoberta da rede local
✅ Scan automático de impressoras
✅ Identificação de fabricante via SysObjectID
✅ Coleta de dados específicos por fabricante
"""

import socket
import struct
import time
import ipaddress
import threading
from queue import Queue
from datetime import datetime
import subprocess
import sys

# ============================================================================
# MAPEAMENTO DE FABRICANTES POR SYS OBJECT ID
# ============================================================================

FABRICANTES = {
    ".1.3.6.1.4.1.2435": "Brother",
    ".1.3.6.1.4.1.11": "HP",
    ".1.3.6.1.4.1.128": "Xerox",
    ".1.3.6.1.4.1.1347": "Kyocera",
    ".1.3.6.1.4.1.367": "Ricoh",
    ".1.3.6.1.4.1.1602": "Canon",
    ".1.3.6.1.4.1.2699": "PWG",
    ".1.3.6.1.4.1.1832": "Samsung",
    ".1.3.6.1.4.1.2238": "Lexmark",
    ".1.3.6.1.4.1.641": "Dell",
    ".1.3.6.1.4.1.2.6.200": "Sharp",
    ".1.3.6.1.4.1.1742": "KonicaMinolta",
    ".1.3.6.1.4.1.694": "OKI",
    ".1.3.6.1.4.1.1248": "Epson",
    ".1.3.6.1.4.1.1572": "Toshiba",
}

# ============================================================================
# OIDS ESPECÍFICAS POR FABRICANTE
# ============================================================================

OIDS_POR_FABRICANTE = {
    "Brother": {
        "sysObjectId_prefix": ".1.3.6.1.4.1.2435",
        "contador_total": "1.3.6.1.2.1.43.10.2.1.4.1.1",  # ✅ Funcionou!
        "contador_pb": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.5.0",
        "contador_color": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.6.0",
        "toner_preto": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.1",
        "toner_color": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.2",
        "status": ".1.3.6.1.4.1.2435.2.3.9.1.1.7.0",
        "modelo": ".1.3.6.1.4.1.2435.2.3.9.1.1.4.0",
        "serie": ".1.3.6.1.4.1.2435.2.3.9.1.1.6.0",
        "firmware": ".1.3.6.1.4.1.2435.2.3.9.1.1.10.0",
        "tambor": ".1.3.6.1.4.1.2435.2.3.9.2.1.5.1.1.1",
    },
    "HP": {
        "sysObjectId_prefix": ".1.3.6.1.4.1.11",
        "contador_total": ".1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.7.0",
        "contador_pb": ".1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.8.0",
        "contador_color": ".1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.9.0",
        "toner_preto": "1.3.6.1.2.1.43.11.1.1.9.1.1",
        "status": "1.3.6.1.2.1.25.3.2.1.5.1",
        "modelo": "1.3.6.1.2.1.1.1.0",
        "serie": "1.3.6.1.2.1.43.5.1.1.17.1",
    },
    "Xerox": {
        "sysObjectId_prefix": ".1.3.6.1.4.1.128",
        "contador_total": ".1.3.6.1.4.1.128.3.4.1.4.1.1",
        "toner_preto": ".1.3.6.1.4.1.128.3.4.1.2.1.1",
        "status": ".1.3.6.1.4.1.128.3.4.1.2.1.2",
    },
    "Kyocera": {
        "sysObjectId_prefix": ".1.3.6.1.4.1.1347",
        "contador_total": ".1.3.6.1.4.1.1347.41.2.1.1.1.3",
        "toner_preto": ".1.3.6.1.4.1.1347.41.2.1.1.1.2",
        "status": ".1.3.6.1.4.1.1347.41.2.1.1.1.5",
    },
    # Adicione mais fabricantes conforme necessário
}

# ============================================================================
# STATUS DE IMPRESSORAS
# ============================================================================

STATUS_IMPRESSORA = {
    "1": "🔄 Inicializando",
    "2": "✅ Pronta",
    "3": "✅ OK / Pronta",
    "4": "⚠️  Aviso",
    "5": "❌ Erro",
    "6": "⏸️  Pausada",
    "7": "🛑 Offline",
    "8": "🔧 Em manutenção",
    "9": "📄 Imprimindo",
    "10": "⏳ Aguardando",
}

def interpretar_status(status):
    """Interpreta o código de status da impressora"""
    status_str = str(status).strip()
    return STATUS_IMPRESSORA.get(status_str, f"Status {status}")

# ============================================================================
# CLIENTE SNMP (SEU CÓDIGO ORIGINAL, APENAS OTIMIZADO)
# ============================================================================

class SNMPClient:
    """Cliente SNMP v2c para impressoras"""
    
    def __init__(self, host, community='public', port=161, timeout=2):
        self.host = host
        self.community = community.encode('utf-8')
        self.port = port
        self.timeout = timeout
        self.request_id = int(time.time() * 1000) % 65536
        
    def _encode_oid(self, oid):
        """Codifica uma OID para formato SNMP"""
        if oid.startswith('.'):
            oid = oid[1:]
        
        try:
            parts = list(map(int, oid.split('.')))
            
            if len(parts) < 2:
                encoded = bytearray()
                for number in parts:
                    if number <= 127:
                        encoded.append(number)
                    else:
                        bytes_needed = (number.bit_length() + 6) // 7
                        for i in range(bytes_needed - 1, -1, -1):
                            byte = (number >> (7 * i)) & 0x7F
                            if i > 0:
                                byte |= 0x80
                            encoded.append(byte)
                return bytes(encoded)
            
            first = parts[0] * 40 + parts[1]
            encoded_parts = [first] + parts[2:]
            
            result = bytearray()
            for number in encoded_parts:
                if number <= 127:
                    result.append(number)
                else:
                    bytes_needed = (number.bit_length() + 6) // 7
                    for i in range(bytes_needed - 1, -1, -1):
                        byte = (number >> (7 * i)) & 0x7F
                        if i > 0:
                            byte |= 0x80
                        result.append(byte)
            return bytes(result)
            
        except ValueError:
            return oid.encode('utf-8')
    
    def _create_snmp_get_packet(self, oid):
        """Cria um pacote SNMP GET request"""
        self.request_id = (self.request_id + 1) % 65536
        
        packet = bytearray()
        packet.append(0x30)
        
        message = bytearray()
        message.extend([0x02, 0x01, 0x01])
        
        message.append(0x04)
        message.append(len(self.community))
        message.extend(self.community)
        
        pdu = bytearray()
        pdu.extend([0x02, 0x02])
        pdu.extend(struct.pack('>H', self.request_id))
        pdu.extend([0x02, 0x01, 0x00, 0x02, 0x01, 0x00])
        
        varbind_list = bytearray()
        varbind = bytearray()
        
        oid_encoded = self._encode_oid(oid)
        varbind.append(0x06)
        varbind.append(len(oid_encoded))
        varbind.extend(oid_encoded)
        varbind.extend([0x05, 0x00])
        
        varbind_list.append(0x30)
        varbind_list.append(len(varbind))
        varbind_list.extend(varbind)
        
        pdu.append(0x30)
        pdu.append(len(varbind_list))
        pdu.extend(varbind_list)
        
        message.append(0xA0)
        message.append(len(pdu))
        message.extend(pdu)
        
        packet.append(len(message))
        packet.extend(message)
        
        return bytes(packet)
    
    def _decode_value(self, data, idx):
        """Decodifica um valor SNMP"""
        if idx >= len(data):
            return idx, None
        
        value_type = data[idx]
        idx += 1
        
        if idx >= len(data):
            return idx, None
            
        length = data[idx]
        idx += 1
        
        if length & 0x80:
            length_bytes = length & 0x7F
            length = 0
            for i in range(length_bytes):
                if idx >= len(data):
                    return idx, None
                length = (length << 8) | data[idx]
                idx += 1
        
        if idx + length > len(data):
            return idx, None
        
        value_data = data[idx:idx+length]
        idx += length
        
        # Decodificar baseado no tipo
        if value_type == 0x02:  # INTEGER
            try:
                value = int.from_bytes(value_data, 'big', signed=False)
                return idx, str(value)
            except:
                return idx, f"INT: {value_data.hex()}"
        
        elif value_type == 0x04:  # OCTET STRING
            try:
                value = value_data.decode('utf-8', errors='ignore').strip()
                value = ''.join(c for c in value if c.isprintable() or c in ' \t\n\r')
                return idx, value
            except:
                return idx, f"HEX: {value_data.hex()}"
        
        elif value_type == 0x06:  # OBJECT IDENTIFIER
            oid_parts = []
            if value_data:
                first = value_data[0]
                oid_parts.append(str(first // 40))
                oid_parts.append(str(first % 40))
                
                current = 0
                for byte in value_data[1:]:
                    current = (current << 7) | (byte & 0x7F)
                    if not (byte & 0x80):
                        oid_parts.append(str(current))
                        current = 0
            return idx, '.' + '.'.join(oid_parts)
        
        elif value_type == 0x05:  # NULL
            return idx, "NULL"
        
        elif value_type == 0x41:  # Counter32
            try:
                value = int.from_bytes(value_data, 'big')
                if length <= 4:
                    # Formata com ponto como separador de milhares
                    valor_formatado = f"{value:,}".replace(',', '.')
                    return idx, valor_formatado
                else:
                    return idx, f"Counter32: {value_data.hex()}"
            except:
                return idx, f"Counter32: {value_data.hex()}"
        
        elif value_type == 0x43:  # TimeTicks
            try:
                value = int.from_bytes(value_data, 'big')
                days = value // 8640000
                hours = (value % 8640000) // 360000
                minutes = (value % 360000) // 6000
                seconds = (value % 6000) // 100
                return idx, f"{days}d {hours}h {minutes}m {seconds}s"
            except:
                return idx, f"TimeTicks: {value_data.hex()}"
        
        elif value_type == 0x80:  # Brother Counter
            try:
                value = int.from_bytes(value_data, 'big')
                valor_formatado = f"{value:,}".replace(',', '.')
                return idx, valor_formatado
            except:
                return idx, f"BrotherCounter: {value_data.hex()}"
        
        else:
            try:
                if length <= 4:
                    value = int.from_bytes(value_data, 'big')
                    valor_formatado = f"{value:,}".replace(',', '.')
                    return idx, valor_formatado
                else:
                    return idx, f"Type 0x{value_type:02x}: {value_data.hex()}"
            except:
                return idx, f"Type 0x{value_type:02x}: {value_data.hex()}"
    
    def _decode_snmp_response(self, data):
        """Decodifica a resposta SNMP"""
        try:
            if len(data) < 2 or data[0] != 0x30:
                return None, "Resposta SNMP inválida"
            
            idx = 2
            
            # Pular versão
            if idx < len(data) and data[idx] == 0x02:
                ver_len = data[idx + 1]
                idx += 2 + ver_len
            else:
                return None, "Versão SNMP não encontrada"
            
            # Pular community
            if idx < len(data) and data[idx] == 0x04:
                comm_len = data[idx + 1]
                idx += 2 + comm_len
            else:
                return None, "Community string não encontrado"
            
            # Pular PDU
            if idx < len(data) and data[idx] in [0xA0, 0xA2]:
                idx += 2
            
            # Pular request ID, error status, error index
            fields_skipped = 0
            while fields_skipped < 3 and idx < len(data):
                if data[idx] == 0x02:
                    fld_len = data[idx + 1]
                    idx += 2 + fld_len
                    fields_skipped += 1
                else:
                    break
            
            # Variable bindings
            if idx < len(data) and data[idx] == 0x30:
                idx += 2
                
                if idx < len(data) and data[idx] == 0x30:
                    idx += 2
                    
                    if idx < len(data) and data[idx] == 0x06:
                        oid_len = data[idx + 1]
                        idx += 2 + oid_len
                    
                    idx, value = self._decode_value(data, idx)
                    
                    if value is not None:
                        return value, None
            
            return None, "Nenhum valor retornado"
            
        except Exception as e:
            return None, f"Erro na decodificação: {str(e)}"
    
    def get(self, oid):
        """Executa uma requisição SNMP GET"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            packet = self._create_snmp_get_packet(oid)
            sock.sendto(packet, (self.host, self.port))
            
            data, addr = sock.recvfrom(65535)
            sock.close()
            
            value, error = self._decode_snmp_response(data)
            
            if error:
                return None, error
            return value, None
            
        except socket.timeout:
            return None, f"Timeout"
        except Exception as e:
            return None, f"Erro: {str(e)}"

# ============================================================================
# AUTO-DESCOBERTA DE REDE E IMPRESSORAS (NOVO!)
# ============================================================================

def descobrir_rede_auto():
    """
    Descobre automaticamente a faixa de rede do computador
    Não precisa configurar nada!
    """
    print("\n🌐 AUTO-DESCOBRINDO REDE LOCAL...")
    
    try:
        # Método 1: Socket (mais confiável)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip_local = s.getsockname()[0]
        s.close()
        
        # Assume máscara /24 (mais comum)
        partes = ip_local.split('.')
        rede = f"{partes[0]}.{partes[1]}.{partes[2]}.0/24"
        print(f"   ✅ Rede detectada via socket: {rede}")
        return rede
        
    except:
        try:
            # Método 2: Hostname
            hostname = socket.gethostname()
            ip_local = socket.gethostbyname(hostname)
            partes = ip_local.split('.')
            rede = f"{partes[0]}.{partes[1]}.{partes[2]}.0/24"
            print(f"   ✅ Rede detectada via hostname: {rede}")
            return rede
        except:
            # Fallback
            print("   ⚠️  Não foi possível detectar, usando 192.168.1.0/24")
            return "192.168.1.0/24"

def scan_impressoras_auto(rede=None, comunidade='public', max_ips=100, timeout=0.3):
    """
    ESCANEIA A REDE AUTOMATICAMENTE E ENCONTRA TODAS AS IMPRESSORAS!
    Não precisa especificar IP ou faixa de rede - ele descobre sozinho!
    """
    
    print("\n" + "="*70)
    print("🔍 AUTO-SCAN: PROCURANDO IMPRESSORAS NA REDE")
    print("="*70)
    
    # Auto-descobrir rede se não for especificada
    if rede is None:
        rede = descobrir_rede_auto()
    
    print(f"   Rede alvo: {rede}")
    print(f"   Comunidade SNMP: {comunidade}")
    print(f"   Timeout: {timeout}s")
    print("-"*70)
    
    try:
        rede_obj = ipaddress.ip_network(rede, strict=False)
        ips = [str(ip) for ip in list(rede_obj.hosts())[:max_ips]]
    except:
        print("   ❌ Rede inválida! Usando fallback...")
        ips = [f"192.168.1.{i}" for i in range(1, 255)]
        ips = ips[:max_ips]
    
    print(f"   Escaneando {len(ips)} IPs...")
    
    fila = Queue()
    threads = []
    
    def testar_ip(ip):
        """Testa um IP específico em busca de impressora"""
        client = SNMPClient(ip, comunidade, timeout=timeout)
        
        # Tenta pegar descrição do sistema
        desc, err1 = client.get("1.3.6.1.2.1.1.1.0")
        if err1:
            return
        
        # Se conseguiu descrição, tenta identificar fabricante
        sys_oid, err2 = client.get("1.3.6.1.2.1.1.2.0")
        
        fabricante = "Desconhecido"
        if not err2 and sys_oid:
            for prefixo, nome in FABRICANTES.items():
                if sys_oid.startswith(prefixo):
                    fabricante = nome
                    break
        
        # Verifica se é impressora (pela descrição ou fabricante)
        desc_lower = desc.lower() if desc else ""
        is_printer = any(p in desc_lower for p in ['print', 'printer', 'laser', 'jet', 'laserjet', 'mfp', 'multifunction'])
        
        if fabricante != "Desconhecido" or is_printer:
            fila.put((ip, fabricante, desc[:100], sys_oid))
            print(f"   ✅ {fabricante:12} - {ip:15} - {desc[:60]}...")
    
    # Criar threads para scan paralelo
    for ip in ips:
        t = threading.Thread(target=testar_ip, args=(ip,))
        t.daemon = True
        t.start()
        threads.append(t)
        
        # Limitar número de threads simultâneas
        if len(threads) >= 50:
            for t in threads:
                t.join(timeout=0.5)
            threads = []
    
    # Aguardar threads restantes
    for t in threads:
        t.join(timeout=1)
    
    # Coletar resultados
    impressoras = []
    while not fila.empty():
        impressoras.append(fila.get())
    
    print("-"*70)
    print(f"\n📊 TOTAL: {len(impressoras)} impressora(s) encontrada(s)")
    
    return impressoras

def coletar_dados_impressora(ip, fabricante, comunidade='public'):
    """
    Coleta TODOS os dados da impressora baseado no fabricante
    Usa as OIDs específicas de cada fabricante
    """
    
    print(f"\n📡 COLETANDO DADOS: {fabricante} - {ip}")
    print("-"*70)
    
    client = SNMPClient(ip, comunidade)
    dados = {"ip": ip, "fabricante": fabricante, "timestamp": datetime.now()}
    
    # OIDs básicas (funcionam em qualquer dispositivo)
    oids_basicas = {
        "descricao": "1.3.6.1.2.1.1.1.0",
        "hostname": "1.3.6.1.2.1.1.5.0",
        "localizacao": "1.3.6.1.2.1.1.6.0",
        "contato": "1.3.6.1.2.1.1.4.0",
        "uptime": "1.3.6.1.2.1.1.3.0",
        "Número de Série": "1.3.6.1.2.1.43.5.1.1.17.1",
        "contador_total": "1.3.6.1.2.1.43.10.2.1.4.1.1",
        "sys_object_id": "1.3.6.1.2.1.1.2.0",

    }
    
    for nome, oid in oids_basicas.items():
        valor, erro = client.get(oid)
        if not erro and valor:
            dados[nome] = valor
            print(f"   ✅ {nome:15}: {str(valor)[:50]}")
    
    # OIDs específicas do fabricante
    if fabricante in OIDS_POR_FABRICANTE:
        oids_esp = OIDS_POR_FABRICANTE[fabricante]
        for nome, oid in oids_esp.items():
            if nome == "sysObjectId_prefix":
                continue
            valor, erro = client.get(oid)
            if not erro and valor:
                dados[nome] = valor
                print(f"   ✅ {nome:20}: {str(valor)[:50]}")
    
    return dados

# ============================================================================
# FUNÇÕES DE RELATÓRIO
# ============================================================================

def gerar_relatorio_txt(impressoras, nome_arquivo=None):
    """Gera relatório em TXT com todas as impressoras encontradas"""
    
    if not nome_arquivo:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        nome_arquivo = f"impressoras_{timestamp}.txt"
    
    with open(nome_arquivo, 'w', encoding='utf-8') as f:
        f.write("="*80 + "\n")
        f.write("RELATÓRIO DE IMPRESSORAS NA REDE\n")
        f.write(f"Gerado em: {datetime.now()}\n")
        f.write(f"Total: {len(impressoras)} impressora(s)\n")
        f.write("="*80 + "\n\n")
        
        for i, printer in enumerate(impressoras, 1):
            f.write(f"IMPRESSORA #{i}\n")
            f.write(f"{'-'*40}\n")
            for chave, valor in printer.items():
                f.write(f"{chave:20}: {valor}\n")
            f.write("\n")
    
    print(f"\n💾 Relatório salvo: {nome_arquivo}")
    return nome_arquivo

# ============================================================================
# FUNÇÃO PRINCIPAL - TUDO AUTOMÁTICO!
# ============================================================================

def main():
    """Função principal - SCAN 100% AUTOMÁTICO!"""
    
    print("="*70)
    print("🖨️  MONITOR DE IMPRESSORAS - AUTO-DESCOBERTA TOTAL")
    print("="*70)
    print("\n🔧 NÃO PRECISA CONFIGURAR NADA!")
    print("   • Rede descoberta automaticamente")
    print("   • Impressoras encontradas automaticamente")
    print("   • Fabricante identificado automaticamente")
    print("   • Dados coletados automaticamente")
    print("="*70)
    
    while True:
        print("\n" + "="*70)
        print("MENU PRINCIPAL")
        print("="*70)
        print("1. 🔍 SCAN COMPLETO - Descobrir TODAS as impressoras")
        print("2. 📊 Monitorar impressora específica")
        print("3. 🌐 Ver rede detectada")
        print("4. 📁 Gerar relatório completo")
        print("5. ❌ Sair")
        
        opcao = input("\nEscolha uma opção: ").strip()
        
        if opcao == "1":
            # SCAN 100% AUTOMÁTICO!
            impressoras = scan_impressoras_auto()
            
            if impressoras:
                print("\n" + "="*70)
                print("📋 IMPRESSORAS ENCONTRADAS:")
                print("="*70)
                
                for i, (ip, fab, desc, oid) in enumerate(impressoras, 1):
                    print(f"\n{i}. {fab} - {ip}")
                    print(f"   {desc[:100]}")
                    
                    # Pergunta se quer coletar dados
                    resp = input(f"   Coletar dados desta impressora? (s/n): ").lower()
                    if resp == 's':
                        dados = coletar_dados_impressora(ip, fab)
                        
                        # Mostrar contador (o que interessa!)
                        if 'contador_total' in dados:
                            print(f"\n   📄 TOTAL DE PÁGINAS: {dados['contador_total']}")
                        if 'toner_preto' in dados:
                            print(f"   🖨️  TONER PRETO: {dados['toner_preto']}%")
                        if 'status' in dados:
                            print(f"   📊 STATUS: {interpretar_status(dados['status'])}")
            
            else:
                print("\n❌ NENHUMA IMPRESSORA ENCONTRADA!")
                print("\nVerifique:")
                print("1. Impressoras estão ligadas?")
                print("2. SNMP está habilitado?")
                print("3. Firewall liberado?")
        
        elif opcao == "2":
            ip = input("\nDigite o IP da impressora: ").strip()
            if ip:
                # Tenta identificar fabricante
                client = SNMPClient(ip)
                sys_oid, _ = client.get("1.3.6.1.2.1.1.2.0")
                
                fabricante = "Desconhecido"
                for prefixo, nome in FABRICANTES.items():
                    if sys_oid and sys_oid.startswith(prefixo):
                        fabricante = nome
                        break
                
                dados = coletar_dados_impressora(ip, fabricante)
                
                # Mostrar contador
                if 'contador_total' in dados:
                    print(f"\n{'='*50}")
                    print(f"📄 TOTAL DE PÁGINAS: {dados['contador_total']}")
                    print(f"{'='*50}")
        
        elif opcao == "3":
            rede = descobrir_rede_auto()
            print(f"\n🌐 Rede detectada: {rede}")
            
            # Mostrar IP local
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(('8.8.8.8', 80))
                ip_local = s.getsockname()[0]
                s.close()
                print(f"💻 IP do computador: {ip_local}")
            except:
                pass
        
        elif opcao == "4":
            print("\n📁 Gerando relatório completo...")
            # Fazer scan e já gerar relatório
            impressoras_raw = scan_impressoras_auto(max_ips=254, timeout=0.5)
            
            impressoras_completas = []
            for ip, fab, desc, oid in impressoras_raw:
                dados = coletar_dados_impressora(ip, fab)
                impressoras_completas.append(dados)
            
            if impressoras_completas:
                gerar_relatorio_txt(impressoras_completas)
        
        elif opcao == "5":
            print("\n👋 Encerrando... Obrigado por usar o Monitor de Impressoras!")
            break
        
        else:
            print("\n❌ Opção inválida!")
        
        input("\nPressione Enter para continuar...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Interrompido pelo usuário")
    except Exception as e:
        print(f"\n❌ Erro: {e}")
        import traceback
        traceback.print_exc()
    
    input("\nPressione Enter para sair...")