# snmp_puro.py
"""
Cliente SNMP v2c PURO em Python - Sem dependências externas
Funciona em Python 3.14+
"""

import socket
import struct
import time
from datetime import datetime

class SNMPClient:
    """Cliente SNMP v2c implementado em Python puro"""
    
    def __init__(self, host, community='public', port=161, timeout=3):
        self.host = host
        self.community = community.encode('utf-8')
        self.port = port
        self.timeout = timeout
        self.request_id = int(time.time() * 1000) % 65536
        
    def _encode_oid(self, oid):
        """Codifica uma OID para formato SNMP"""
        parts = list(map(int, oid.split('.')))
        
        # Primeiros dois números são codificados juntos
        if len(parts) >= 2:
            first = parts[0] * 40 + parts[1]
            encoded = [first] + parts[2:]
        else:
            encoded = parts
            
        result = bytearray()
        for number in encoded:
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
    
    def _create_snmp_get_packet(self, oid):
        """Cria um pacote SNMP GET request"""
        # Sequência da mensagem SNMP
        message = bytearray()
        
        # Versão SNMP (1 = v2c)
        message.extend(b'\x02\x01\x01')  # INTEGER, length 1, value 1
        
        # Community string
        community_bytes = self.community
        message.extend(b'\x04' + struct.pack('B', len(community_bytes)) + community_bytes)
        
        # PDU GET request
        pdu = bytearray()
        
        # Request ID
        self.request_id = (self.request_id + 1) % 65536
        pdu.extend(b'\x02\x02' + struct.pack('>H', self.request_id))
        
        # Error status e index (0)
        pdu.extend(b'\x02\x01\x00\x02\x01\x00')
        
        # Variable bindings (lista de OIDs)
        varbind_list = bytearray()
        
        # Cada varbind
        varbind = bytearray()
        
        # OID
        oid_encoded = self._encode_oid(oid)
        varbind.extend(b'\x06' + struct.pack('B', len(oid_encoded)) + oid_encoded)
        
        # Valor (Null para GET request)
        varbind.extend(b'\x05\x00')  # NULL
        
        # Adicionar varbind à lista
        varbind_list.extend(b'\x30' + struct.pack('B', len(varbind)) + varbind)
        
        # Adicionar lista de varbind ao PDU
        pdu.extend(b'\x30' + struct.pack('B', len(varbind_list)) + varbind_list)
        
        # Adicionar PDU à mensagem
        pdu_type = b'\xa0'  # GET request PDU type
        message.extend(pdu_type + struct.pack('B', len(pdu)) + pdu)
        
        # Mensagem completa
        full_message = b'\x30' + struct.pack('B', len(message)) + message
        
        return full_message
    
    def _decode_snmp_response(self, data):
        """Decodifica a resposta SNMP (versão simplificada)"""
        try:
            # Verificar se é uma sequência SNMP
            if data[0] != 0x30:
                return None, "Formato inválido"
            
            # Pular cabeçalho e extrair dados
            idx = 2  # Pular type e length
            
            # Versão (deve ser 1)
            if data[idx] != 0x02:
                return None, "Versão SNMP inválida"
            idx += 3  # Pular INTEGER type, length, value
            
            # Community string
            if data[idx] != 0x04:
                return None, "Community string inválido"
            comm_length = data[idx + 1]
            idx += 2 + comm_length
            
            # Tipo PDU (deve ser resposta GET - 0xA2)
            if data[idx] != 0xA2:
                return None, "Não é resposta GET"
            idx += 2  # Pular type e length do PDU
            
            # Request ID (pular)
            if data[idx] == 0x02:
                req_id_len = data[idx + 1]
                idx += 2 + req_id_len
            
            # Error status (deve ser 0)
            if data[idx] == 0x02:
                err_len = data[idx + 1]
                error_status = int.from_bytes(data[idx+2:idx+2+err_len], 'big')
                if error_status != 0:
                    return None, f"Erro SNMP: {error_status}"
                idx += 2 + err_len
            
            # Error index (pular)
            if data[idx] == 0x02:
                err_idx_len = data[idx + 1]
                idx += 2 + err_idx_len
            
            # Variable bindings
            if data[idx] == 0x30:
                idx += 2  # Pular SEQUENCE type e length
                
                # Cada varbind
                if data[idx] == 0x30:
                    idx += 2  # Pular SEQUENCE type e length
                    
                    # OID (pular)
                    if data[idx] == 0x06:
                        oid_len = data[idx + 1]
                        idx += 2 + oid_len
                    
                    # Valor
                    if idx < len(data):
                        value_type = data[idx]
                        value_len = data[idx + 1]
                        
                        if value_type == 0x04:  # OCTET STRING
                            value = data[idx+2:idx+2+value_len].decode('utf-8', errors='ignore')
                            return value.strip(), None
                        elif value_type == 0x02:  # INTEGER
                            value = int.from_bytes(data[idx+2:idx+2+value_len], 'big')
                            return str(value), None
                        elif value_type == 0x06:  # OBJECT IDENTIFIER
                            # Decodificar OID
                            oid_parts = []
                            for byte in data[idx+2:idx+2+value_len]:
                                oid_parts.append(str(byte))
                            return '.'.join(oid_parts), None
            
            return None, "Não foi possível decodificar resposta"
            
        except Exception as e:
            return None, f"Erro na decodificação: {str(e)}"
    
    def get(self, oid):
        """Executa uma requisição SNMP GET"""
        try:
            # Criar socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            # Criar pacote SNMP
            packet = self._create_snmp_get_packet(oid)
            
            # Enviar
            sock.sendto(packet, (self.host, self.port))
            
            # Receber resposta
            data, addr = sock.recvfrom(4096)
            
            # Decodificar
            value, error = self._decode_snmp_response(data)
            
            sock.close()
            
            if error:
                return None, error
            return value, None
            
        except socket.timeout:
            return None, f"Timeout - {self.host} não respondeu"
        except ConnectionRefusedError:
            return None, f"Conexão recusada - porta {self.port} fechada"
        except Exception as e:
            return None, f"Erro: {str(e)}"

# Funções de alto nível
def snmp_get(host, oid, community='public'):
    """Função simples para GET SNMP"""
    client = SNMPClient(host, community)
    return client.get(oid)

def testar_impressora(ip, comunidade='public'):
    """Testa conexão com uma impressora"""
    print(f"\n🔌 Testando {ip}...")
    
    # OIDs de teste
    oids_teste = [
        ("Descrição do Sistema", "1.3.6.1.2.1.1.1.0"),
        ("Nome do Sistema", "1.3.6.1.2.1.1.5.0"),
        ("IP",   ".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0"),
    ]
    
    for nome, oid in oids_teste:
        print(f"  {nome}...", end="")
        valor, erro = snmp_get(ip, oid, comunidade)
        
        if erro:
            print(f" ✗ {erro}")
            if "Timeout" in erro:
                return False
        else:
            print(f" ✓ {valor[:50]}..." if len(str(valor)) > 50 else f" ✓ {valor}")
    
    return True

if __name__ == "__main__":
    print("="*60)
    print("CLIENTE SNMP PURO EM PYTHON")
    print("="*60)
    
    # Teste rápido
    ip_teste = "192.168.15.77"  # ALTERE AQUI!
    
    print(f"\nTestando conexão SNMP com {ip_teste}...")
    print("-"*60)
    
    sucesso = testar_impressora(ip_teste)
    
    if sucesso:
        print("\n" + "="*60)
        print("✅ CONEXÃO BEM-SUCEDIDA!")
        print("="*60)
        
        # Mostrar mais informações
        print("\n📋 Informações do sistema:")
        
        oids_info = {
            "Total de pagina": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.10",
            "Nivel de toner preto": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.13",
            "Status": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.2",
        }
        
        for nome, oid in oids_info.items():
            valor, erro = snmp_get(ip_teste, oid)
            if not erro:
                print(f"  {nome}: {valor}")
    else:
        print("\n" + "="*60)
        print("❌ FALHA NA CONEXÃO")
        print("\nPossíveis causas:")
        print("1. IP incorreto")
        print("2. SNMP não habilitado na impressora")
        print("3. Firewall bloqueando porta 161/UDP")
        print("4. Community string diferente de 'public'")
        print("="*60)
    
    input("\nPressione Enter para sair...")