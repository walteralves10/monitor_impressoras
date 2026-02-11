# snmp_impressoras.py
"""
Cliente SNMP v2c para impressoras - Especialmente Brother
Funciona em Python 3.14+ sem dependências externas
"""

import socket
import struct
import time
import binascii
from datetime import datetime

# Mapeamento de status para impressoras Brother
BROTHER_STATUS = {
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

def interpretar_status_brother(status):
    """Interpreta o código de status da Brother"""
    status_str = str(status).strip()
    return BROTHER_STATUS.get(status_str, f"Status {status}")

class SNMPClient:
    """Cliente SNMP v2c para impressoras"""
    
    def __init__(self, host, community='public', port=161, timeout=3):
        self.host = host
        self.community = community.encode('utf-8')
        self.port = port
        self.timeout = timeout
        self.request_id = int(time.time() * 1000) % 65536
        
    def _ber_encode_length(self, length):
        """Codifica o comprimento no formato BER"""
        if length <= 127:
            return bytes([length])
        else:
            # Comprimento em formato longo
            length_bytes = length.to_bytes((length.bit_length() + 7) // 8, 'big')
            return bytes([0x80 | len(length_bytes)]) + length_bytes
    
    def _encode_oid(self, oid):
        """Codifica uma OID para formato SNMP - VERSÃO CORRIGIDA"""
        # Remover ponto inicial se existir
        if oid.startswith('.'):
            oid = oid[1:]
        
        try:
            parts = list(map(int, oid.split('.')))
            
            # Verificar se há partes suficientes
            if len(parts) < 2:
                # OID muito curta, retornar como está
                encoded = bytearray()
                for number in parts:
                    if number <= 127:
                        encoded.append(number)
                    else:
                        # Codificação para números grandes
                        bytes_needed = (number.bit_length() + 6) // 7
                        for i in range(bytes_needed - 1, -1, -1):
                            byte = (number >> (7 * i)) & 0x7F
                            if i > 0:
                                byte |= 0x80
                            encoded.append(byte)
                return bytes(encoded)
            
            # Primeiros dois números são codificados juntos
            first = parts[0] * 40 + parts[1]
            encoded_parts = [first] + parts[2:]
            
            result = bytearray()
            for number in encoded_parts:
                if number <= 127:
                    result.append(number)
                else:
                    # Codificação de números grandes
                    bytes_needed = (number.bit_length() + 6) // 7
                    for i in range(bytes_needed - 1, -1, -1):
                        byte = (number >> (7 * i)) & 0x7F
                        if i > 0:
                            byte |= 0x80
                        result.append(byte)
            return bytes(result)
            
        except ValueError as e:
            print(f"⚠ Aviso: OID '{oid}' contém partes não numéricas")
            # Tentar codificar como string se falhar
            return oid.encode('utf-8')
    
    def _create_snmp_get_packet(self, oid):
        """Cria um pacote SNMP GET request - VERSÃO SIMPLIFICADA"""
        # Aumentar request ID
        self.request_id = (self.request_id + 1) % 65536
        
        # Construir pacote manualmente (formato simplificado)
        packet = bytearray()
        
        # SEQUENCE (mensagem completa)
        packet.append(0x30)  # SEQUENCE type
        
        # Mensagem SNMP v2c
        message = bytearray()
        
        # Versão SNMP v2c (INTEGER 1)
        message.extend([0x02, 0x01, 0x01])
        
        # Community string
        message.append(0x04)  # OCTET STRING type
        message.append(len(self.community))
        message.extend(self.community)
        
        # PDU GET request
        pdu = bytearray()
        
        # Request ID (INTEGER)
        pdu.extend([0x02, 0x02])  # INTEGER, 2 bytes
        pdu.extend(struct.pack('>H', self.request_id))
        
        # Error status (INTEGER 0)
        pdu.extend([0x02, 0x01, 0x00])
        
        # Error index (INTEGER 0)
        pdu.extend([0x02, 0x01, 0x00])
        
        # Variable bindings (SEQUENCE)
        varbind_list = bytearray()
        
        # Single varbind (SEQUENCE)
        varbind = bytearray()
        
        # OID (OBJECT IDENTIFIER)
        oid_encoded = self._encode_oid(oid)
        varbind.append(0x06)  # OBJECT IDENTIFIER type
        varbind.append(len(oid_encoded))
        varbind.extend(oid_encoded)
        
        # Value (NULL para GET request)
        varbind.extend([0x05, 0x00])  # NULL type, length 0
        
        # Adicionar varbind à lista
        varbind_list.append(0x30)  # SEQUENCE type
        varbind_list.append(len(varbind))
        varbind_list.extend(varbind)
        
        # Adicionar lista de varbind ao PDU
        pdu.append(0x30)  # SEQUENCE type
        pdu.append(len(varbind_list))
        pdu.extend(varbind_list)
        
        # Adicionar PDU à mensagem (GET request = 0xA0)
        message.append(0xA0)  # GET request PDU type
        message.append(len(pdu))
        message.extend(pdu)
        
        # Adicionar mensagem ao pacote
        packet.append(len(message))
        packet.extend(message)
        
        return bytes(packet)
    
    def _decode_value(self, data, idx):
        # """Decodifica um valor SNMP - VERSÃO CORRIGIDA PARA BROTHER"""
        if idx >= len(data):
            return idx, None
        
        value_type = data[idx]
        idx += 1
        
        # Obter comprimento
        if idx >= len(data):
            return idx, None
            
        length = data[idx]
        idx += 1
        
        # Se length > 127, é formato longo
        if length & 0x80:
            length_bytes = length & 0x7F
            length = 0
            for i in range(length_bytes):
                if idx >= len(data):
                    return idx, None
                length = (length << 8) | data[idx]
                idx += 1
        
        # Extrair dados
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
        
        elif value_type == 0x41:  # Counter32 (este é o tipo correto para contadores)
            try:
                if length == 4:  # 4 bytes = Counter32 padrão
                    value = int.from_bytes(value_data, 'big')
                    return idx, f"{value:,}"  # Formato com milhares
                elif length == 3:  # 3 bytes = Counter24 (alguns dispositivos)
                    value = int.from_bytes(value_data, 'big')
                    return idx, f"{value:,}"
                elif length == 2:  # 2 bytes = Counter16
                    value = int.from_bytes(value_data, 'big')
                    return idx, str(value)
                else:
                    value = int.from_bytes(value_data, 'big')
                    return idx, f"{value:,}"
            except:
                return idx, f"Counter32: {value_data.hex()}"
        
        elif value_type == 0x43:  # TimeTicks (SEU TEMPO DE ATIVIDADE)
            try:
                value = int.from_bytes(value_data, 'big')
                # Converter para formato legível
                days = value // 8640000
                hours = (value % 8640000) // 360000
                minutes = (value % 360000) // 6000
                seconds = (value % 6000) // 100
                return idx, f"{days}d {hours}h {minutes}m {seconds}s"
            except:
                return idx, f"TimeTicks: {value_data.hex()}"
        
        # === TIPOS ESPECÍFICOS DA BROTHER ===
        elif value_type == 0x80:  # Brother Counter (contadores de página)
            try:
                # Tentar interpretar como número
                if length == 4:  # 4 bytes = Counter32
                    value = int.from_bytes(value_data, 'big')
                    return idx, f"{value:,}"  # Formato com milhares
                elif length == 2:  # 2 bytes = Counter16
                    value = int.from_bytes(value_data, 'big')
                    return idx, str(value)
                else:
                    value = int.from_bytes(value_data, 'big')
                    return idx, str(value)
            except:
                return idx, f"BrotherCounter: {value_data.hex()}"
        
        elif value_type == 0x81:  # Brother Level (níveis de toner, firmware)
            try:
                if length == 1:  # 1 byte = porcentagem
                    value = int.from_bytes(value_data, 'big')
                    return idx, f"{value}%"
                else:
                    value = int.from_bytes(value_data, 'big')
                    return idx, str(value)
            except:
                return idx, f"BrotherLevel: {value_data.hex()}"
        
        elif value_type == 0x44:  # Brother Gauge (gauge32)
            try:
                value = int.from_bytes(value_data, 'big')
                return idx, str(value)
            except:
                return idx, f"BrotherGauge: {value_data.hex()}"
        
        else:
            # Para outros tipos, tentar interpretar como número
            try:
                if length <= 4:
                    value = int.from_bytes(value_data, 'big')
                    return idx, str(value)
                else:
                    return idx, f"Type 0x{value_type:02x}: {value_data.hex()}"
            except:
                return idx, f"Type 0x{value_type:02x}: {value_data.hex()}"
    
    def _decode_snmp_response(self, data):
        """Decodifica a resposta SNMP - VERSÃO CORRIGIDA"""
        try:
            if len(data) < 2 or data[0] != 0x30:
                return None, "Resposta SNMP inválida"
            
            idx = 2  # Pular SEQUENCE e length
            
            # Verificar versão
            if idx >= len(data):
                return None, "Dados insuficientes"
            
            # Pular versão
            if data[idx] == 0x02:
                ver_len = data[idx + 1]
                idx += 2 + ver_len
            else:
                return None, "Versão SNMP não encontrada"
            
            # Community string
            if idx < len(data) and data[idx] == 0x04:
                comm_len = data[idx + 1]
                idx += 2 + comm_len
            else:
                return None, "Community string não encontrado"
            
            # Tipo PDU (GET response = 0xA2)
            if idx < len(data) and data[idx] == 0xA2:
                idx += 2  # Pular type e length do PDU
            else:
                # Pode ser outro tipo, tentar continuar
                if idx < len(data):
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
                idx += 2  # Pular SEQUENCE
                
                # Varbind
                if idx < len(data) and data[idx] == 0x30:
                    idx += 2  # Pular SEQUENCE
                    
                    # Pular OID
                    if idx < len(data) and data[idx] == 0x06:
                        oid_len = data[idx + 1]
                        idx += 2 + oid_len
                    
                    # Obter valor (agora com suporte a tipos Brother)
                    idx, value = self._decode_value(data, idx)
                    
                    if value is not None:
                        return value, None
            
            return None, "Nenhum valor retornado"
            
        except Exception as e:
            return None, f"Erro na decodificação: {str(e)}"
    
    def get(self, oid):
        """Executa uma requisição SNMP GET"""
        try:
            # Criar socket UDP
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            # Criar pacote SNMP
            packet = self._create_snmp_get_packet(oid)
            
            # Debug: mostrar pacote
            # print(f"Pacote enviado ({len(packet)} bytes): {packet.hex()}")
            
            # Enviar
            sock.sendto(packet, (self.host, self.port))
            
            # Receber resposta
            data, addr = sock.recvfrom(65535)
            
            # Debug: mostrar resposta
            # print(f"Resposta recebida ({len(data)} bytes): {data.hex()[:100]}...")
            
            # Decodificar
            value, error = self._decode_snmp_response(data)
            
            sock.close()
            
            if error:
                return None, error
            return value, None
            
        except socket.timeout:
            return None, f"Timeout - {self.host} não respondeu em {self.timeout}s"
        except ConnectionRefusedError:
            return None, f"Conexão recusada - porta {self.port} fechada"
        except Exception as e:
            return None, f"Erro: {type(e).__name__}: {str(e)}"

# ============================================================================
# FUNÇÕES ESPECÍFICAS PARA IMPRESSORAS BROTHER
# ============================================================================

def get_oids_brother():
    """Retorna OIDs específicas para impressoras Brother"""
    return {
        # Informações básicas
        "Descrição do Sistema": "1.3.6.1.2.1.1.1.0",
        "Nome do Sistema": "1.3.6.1.2.1.1.5.0",
        "Localização": "1.3.6.1.2.1.1.6.0",
        "Contato": "1.3.6.1.2.1.1.4.0",
        "Tempo de Atividade": "1.3.6.1.2.1.1.3.0",
        
        # Brother específico - Contadores de página
        "Contador Total Páginas (Brother)": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0",
        "Contador Total Páginas (Geral)": "1.3.6.1.2.1.43.10.2.1.4.1.1",
        "Contador Páginas Preto&Branco": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.5.0",
        "Contador Páginas Coloridas": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.6.0",
        
        # Status da impressora
        "Status da Impressora": ".1.3.6.1.4.1.2435.2.3.9.1.1.7.0",
        "Status do Tambor": ".1.3.6.1.4.1.2435.2.3.9.2.1.5.1.1.1",
        
        # Níveis de toner/tinta
        "Nível Toner Preto": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.1",
        "Nível Toner Colorido": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.2",
        
        # Outras OIDs Brother úteis
        "Modelo Brother": ".1.3.6.1.4.1.2435.2.3.9.1.1.4.0",
        "Número de Série 1": ".1.3.6.1.4.1.2435.2.3.9.1.1.6.0",
        "Número de Série 2": "1.3.6.1.2.1.43.5.1.1.17.1",
        "Número de Série 3": "1.3.6.1.2.1.43.5.1.1.16.1",
        "Versão do Firmware": ".1.3.6.1.4.1.2435.2.3.9.1.1.10.0",
    }

def testar_conexao_basica(ip, comunidade='public'):
    """Testa conexão básica com a impressora"""
    print(f"\n🔌 Testando conexão básica com {ip}...")
    print("-" * 60)
    
    client = SNMPClient(ip, comunidade)
    
    # Testar OID básica primeiro
    valor, erro = client.get("1.3.6.1.2.1.1.1.0")
    
    if erro:
        print(f"❌ Falha: {erro}")
        return False
    else:
        print(f"✅ Conexão estabelecida!")
        print(f"📋 Descrição: {valor[:100]}...")
        return True

def monitorar_impressora_brother(ip, comunidade='public'):
    """Monitora uma impressora Brother"""
    
    print(f"\n🖨️  MONITORANDO IMPRESSORA BROTHER: {ip}")
    print("=" * 70)
    
    client = SNMPClient(ip, comunidade)
    oids = get_oids_brother()
    
    resultados = {}
    
    for nome, oid in oids.items():
        print(f"  {nome:40}", end="")
        valor, erro = client.get(oid)
        
        if erro:
            if "No Such Object" in erro or "Nenhum valor" in erro:
                print("❓ Não suportado")
                resultados[nome] = "Não suportado"
            elif "Timeout" in erro:
                print("⏰ Timeout")
                resultados[nome] = "Timeout"
            else:
                print(f"❌ {erro[:30]}")
                resultados[nome] = f"Erro: {erro}"
        else:
            if valor:
                print(f"✅ {str(valor)[:50]}")
                resultados[nome] = valor
            else:
                print("⚠  Vazio")
                resultados[nome] = "Vazio"
    
    # Salvar resultados
    nome_arquivo = f"brother_{ip.replace('.', '_')}_{datetime.now().strftime('%Y%m%d_%H%M')}.txt"
    
    with open(nome_arquivo, 'w', encoding='utf-8') as f:
        f.write(f"Relatório Impressora Brother\n")
        f.write(f"Data: {datetime.now()}\n")
        f.write(f"IP: {ip}\n")
        f.write(f"Comunidade: {comunidade}\n")
        f.write("="*70 + "\n\n")
        
        for nome, valor in resultados.items():
            f.write(f"{nome}: {valor}\n")
    
    print(f"\n💾 Relatório salvo em: {nome_arquivo}")
    print("=" * 70)
    
    return resultados

# ============================================================================
# FUNÇÃO PRINCIPAL
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("MONITOR DE IMPRESSORAS BROTHER - SNMP Python Puro")
    print("=" * 70)
    
    # IP da sua impressora Brother - MUDE AQUI!
    IP_IMPRESSORA = "192.168.15.12"  # <--- ALTERE PARA O IP DA SUA IMPRESSORA!
    COMUNIDADE_SNMP = "public"
    
    print(f"\nConfiguração:")
    print(f"  IP: {IP_IMPRESSORA}")
    print(f"  Comunidade SNMP: {COMUNIDADE_SNMP}")
    print(f"  Python: 3.14+")
    
    # Menu
    while True:
        print("\n" + "=" * 70)
        print("OPÇÕES:")
        print("  1. Testar conexão básica")
        print("  2. Monitorar impressora Brother (todas informações)")
        print("  3. Testar OID específica")
        print("  4. Sair")
        
        opcao = input("\nEscolha uma opção (1-4): ").strip()
        
        if opcao == "1":
            if testar_conexao_basica(IP_IMPRESSORA, COMUNIDADE_SNMP):
                print("\n✅ Teste de conexão bem-sucedido!")
            else:
                print("\n❌ Falha no teste de conexão")
                print("\nVerifique:")
                print("  1. IP correto da impressora")
                print("  2. SNMP habilitado na impressora")
                print("  3. Comunidade SNMP (padrão: 'public')")
                print("  4. Firewall (porta 161/UDP aberta)")
        
        elif opcao == "2":
            resultados = monitorar_impressora_brother(IP_IMPRESSORA, COMUNIDADE_SNMP)
            
            # Mostrar resumo
            print("\n📊 RESUMO IMPORTANTE:")
            if "Contador Total Páginas (Brother)" in resultados:
                print(f"  • Total de páginas: {resultados['Contador Total Páginas (Geral)']}")
            
            if "Status da Impressora" in resultados:
                status_raw = resultados['Status da Impressora']
                status_interpretado = interpretar_status_brother(status_raw)
                print(f"  • Status: {status_interpretado}")
        
        elif opcao == "3":
            oid = input("\nDigite a OID (ex: .1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0): ").strip()
            
            if oid:
                client = SNMPClient(IP_IMPRESSORA, COMUNIDADE_SNMP)
                valor, erro = client.get(oid)
                
                if erro:
                    print(f"\n❌ Erro: {erro}")
                else:
                    print(f"\n✅ Valor: {valor}")
                    
                    # Tentar interpretar como número
                    try:
                        if valor.isdigit():
                            print(f"   (Número: {int(valor):,})")
                    except:
                        pass
        
        elif opcao == "4":
            print("\n👋 Encerrando...")
            break
        
        else:
            print("\n❌ Opção inválida!")
        
        input("\nPressione Enter para continuar...")