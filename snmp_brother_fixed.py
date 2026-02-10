# snmp_brother_fixed.py
"""
Cliente SNMP especializado para impressoras Brother
"""

import socket
import struct
import time
from datetime import datetime

class BrotherSNMPClient:
    """Cliente SNMP otimizado para Brother"""
    
    def __init__(self, host, community='public', port=161, timeout=5):
        self.host = host
        self.community = community.encode('utf-8')
        self.port = port
        self.timeout = timeout
        self.request_id = int(time.time() * 1000) % 65536
    
    def _encode_oid(self, oid):
        """Codifica OID para formato SNMP - versão simplificada"""
        # Remover ponto inicial se existir
        if oid.startswith('.'):
            oid = oid[1:]
        
        parts = oid.split('.')
        encoded = bytearray()
        
        for part in parts:
            try:
                num = int(part)
                if num < 128:
                    encoded.append(num)
                else:
                    # Codificação para números grandes
                    bytes_needed = 0
                    temp = num
                    while temp > 0:
                        bytes_needed += 1
                        temp >>= 7
                    
                    for i in range(bytes_needed - 1, -1, -1):
                        byte = (num >> (7 * i)) & 0x7F
                        if i > 0:
                            byte |= 0x80
                        encoded.append(byte)
            except ValueError:
                # Se não for número, tratar como string
                encoded.extend(part.encode())
        
        return bytes(encoded)
    
    def _create_get_packet(self, oid):
        """Cria pacote SNMP GET request"""
        # Aumentar ID da requisição
        self.request_id = (self.request_id + 1) % 65536
        
        # Construir pacote passo a passo
        packet = bytearray()
        
        # 1. SEQUENCE da mensagem completa
        packet.append(0x30)  # SEQUENCE
        # Length será calculado depois
        msg_start = len(packet)
        
        # 2. Versão SNMP v2c (INTEGER 1)
        packet.extend([0x02, 0x01, 0x01])
        
        # 3. Community string
        packet.append(0x04)  # OCTET STRING
        packet.append(len(self.community))
        packet.extend(self.community)
        
        # 4. PDU GET request (0xA0)
        pdu_start = len(packet)
        packet.append(0xA0)  # GET request
        # Length do PDU será calculado
        
        # 5. Request ID (INTEGER)
        req_id = struct.pack('>I', self.request_id)[-2:]  # 2 bytes
        packet.extend([0x02, 0x02])
        packet.extend(req_id)
        
        # 6. Error status (INTEGER 0)
        packet.extend([0x02, 0x01, 0x00])
        
        # 7. Error index (INTEGER 0)
        packet.extend([0x02, 0x01, 0x00])
        
        # 8. Variable bindings (SEQUENCE)
        vb_start = len(packet)
        packet.append(0x30)  # SEQUENCE
        # Length será calculado
        
        # 9. Single varbind (SEQUENCE)
        varbind_start = len(packet)
        packet.append(0x30)  # SEQUENCE
        
        # 10. OID (OBJECT IDENTIFIER)
        oid_encoded = self._encode_oid(oid)
        packet.append(0x06)  # OBJECT IDENTIFIER
        packet.append(len(oid_encoded))
        packet.extend(oid_encoded)
        
        # 11. Value (NULL para GET request)
        packet.extend([0x05, 0x00])  # NULL
        
        # Calcular tamanhos
        varbind_len = len(packet) - varbind_start - 1
        packet[varbind_start] = 0x30
        packet.insert(varbind_start + 1, varbind_len)
        
        vb_len = len(packet) - vb_start - 1
        packet[vb_start] = 0x30
        packet.insert(vb_start + 1, vb_len)
        
        pdu_len = len(packet) - pdu_start - 1
        packet[pdu_start] = 0xA0
        packet.insert(pdu_start + 1, pdu_len)
        
        msg_len = len(packet) - msg_start
        packet[msg_start - 1] = 0x30
        packet.insert(msg_start, msg_len)
        
        # Adicionar SEQUENCE final
        total_len = len(packet)
        packet.insert(0, 0x30)
        packet.insert(1, total_len)
        
        return bytes(packet)
    
    def _parse_response(self, data):
        """Analisa resposta SNMP - versão robusta"""
        try:
            if not data or len(data) < 10:
                return None, "Resposta muito curta"
            
            idx = 0
            
            # Verificar SEQUENCE inicial
            if data[idx] != 0x30:
                return None, "Não é SEQUENCE SNMP"
            idx += 2  # Pular type e length
            
            # Versão SNMP
            if idx >= len(data) or data[idx] != 0x02:
                return None, "Versão não encontrada"
            idx += 3
            
            # Community string
            if idx >= len(data) or data[idx] != 0x04:
                return None, "Community não encontrado"
            comm_len = data[idx + 1]
            idx += 2 + comm_len
            
            # Tipo PDU (deve ser 0xA2 para resposta GET)
            if idx >= len(data) or data[idx] not in [0xA2, 0xA0]:
                return None, f"PDU inválido: 0x{data[idx]:02x}"
            idx += 2
            
            # Pular request ID, error status, error index
            skip_fields = 0
            while skip_fields < 3 and idx < len(data):
                if data[idx] == 0x02:  # INTEGER
                    length = data[idx + 1]
                    idx += 2 + length
                    skip_fields += 1
                else:
                    break
            
            # Variable bindings
            if idx < len(data) and data[idx] == 0x30:
                idx += 2  # Pular SEQUENCE e length
                
                # Varbind
                if idx < len(data) and data[idx] == 0x30:
                    idx += 2  # Pular SEQUENCE e length
                    
                    # Pular OID
                    if idx < len(data) and data[idx] == 0x06:
                        oid_len = data[idx + 1]
                        idx += 2 + oid_len
                    
                    # Extrair valor
                    if idx < len(data):
                        value_type = data[idx]
                        idx += 1
                        
                        if idx < len(data):
                            length = data[idx]
                            idx += 1
                            
                            # Se length > 127, é formato longo
                            if length & 0x80:
                                length_bytes = length & 0x7F
                                length = 0
                                for i in range(length_bytes):
                                    if idx >= len(data):
                                        break
                                    length = (length << 8) | data[idx]
                                    idx += 1
                            
                            # Extrair dados do valor
                            if idx + length <= len(data):
                                value_data = data[idx:idx+length]
                                
                                # Decodificar baseado no tipo
                                if value_type == 0x02:  # INTEGER
                                    try:
                                        value = int.from_bytes(value_data, 'big', signed=False)
                                        return str(value), None
                                    except:
                                        return f"INT: {value_data.hex()}", None
                                
                                elif value_type == 0x04:  # OCTET STRING
                                    try:
                                        return value_data.decode('utf-8', errors='ignore').strip(), None
                                    except:
                                        return f"STR: {value_data.hex()}", None
                                
                                elif value_type == 0x06:  # OBJECT IDENTIFIER
                                    return f"OID: {value_data.hex()}", None
                                
                                elif value_type == 0x41:  # Counter32
                                    try:
                                        value = int.from_bytes(value_data, 'big')
                                        return str(value), None
                                    except:
                                        return f"CNT: {value_data.hex()}", None
                                
                                elif value_type == 0x42:  # Gauge32
                                    try:
                                        value = int.from_bytes(value_data, 'big')
                                        return str(value), None
                                    except:
                                        return f"GAU: {value_data.hex()}", None
                                
                                elif value_type == 0x43:  # TimeTicks
                                    try:
                                        value = int.from_bytes(value_data, 'big')
                                        # Converter para tempo legível
                                        days = value // 8640000
                                        hours = (value % 8640000) // 360000
                                        minutes = (value % 360000) // 6000
                                        seconds = (value % 6000) // 100
                                        return f"{days}d {hours}h {minutes}m {seconds}s", None
                                    except:
                                        return f"TT: {value_data.hex()}", None
                                
                                elif value_type == 0x80:  # Brother específico (provavelmente Counter32)
                                    try:
                                        # Brother usa 0x80 para Counter32
                                        value = int.from_bytes(value_data, 'big')
                                        return str(value), None
                                    except:
                                        return f"BR: {value_data.hex()}", None
                                
                                else:
                                    return f"Type 0x{value_type:02x}: {value_data.hex()}", None
            
            return None, "Valor não encontrado na resposta"
            
        except Exception as e:
            return None, f"Erro no parser: {str(e)}"
    
    def get_raw(self, oid):
        """Obtém valor RAW - útil para debugging"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            packet = self._create_get_packet(oid)
            sock.sendto(packet, (self.host, self.port))
            
            data, addr = sock.recvfrom(65535)
            sock.close()
            
            return data, None
            
        except socket.timeout:
            return None, "Timeout"
        except Exception as e:
            return None, str(e)
    
    def get(self, oid):
        """Executa GET SNMP e retorna valor interpretado"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            packet = self._create_get_packet(oid)
            
            # Debug opcional
            # print(f"Enviando para {self.host}:{self.port}")
            # print(f"Pacote ({len(packet)}): {packet.hex()}")
            
            sock.sendto(packet, (self.host, self.port))
            
            data, addr = sock.recvfrom(65535)
            sock.close()
            
            # Debug opcional
            # print(f"Resposta ({len(data)}): {data.hex()}")
            
            return self._parse_response(data)
            
        except socket.timeout:
            return None, f"Timeout - {self.host} não respondeu"
        except Exception as e:
            return None, f"Erro: {str(e)}"

# ============================================================================
# TESTES ESPECÍFICOS PARA BROTHER
# ============================================================================

def testar_brother_especifico(ip):
    """Testa OIDs específicas da Brother"""
    
    print(f"\n🧪 TESTANDO IMPRESSORA BROTHER: {ip}")
    print("=" * 70)
    
    client = BrotherSNMPClient(ip)
    
    # OIDs Brother importantes
    oids_teste = {
        "sysDescr": "1.3.6.1.2.1.1.1.0",
        "sysName": "1.3.6.1.2.1.1.5.0",
        "Contador Total (Brother)": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0",
        "Contador PB": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.5.0",
        "Contador Color": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.6.0",
        "Modelo Brother": ".1.3.6.1.4.1.2435.2.3.9.1.1.4.0",
        "Número Série": ".1.3.6.1.4.1.2435.2.3.9.1.1.6.0",
        "Status": ".1.3.6.1.4.1.2435.2.3.9.1.1.7.0",
    }
    
    resultados = {}
    
    for nome, oid in oids_teste.items():
        print(f"{nome:30}", end="")
        valor, erro = client.get(oid)
        
        if erro:
            print(f"❌ {erro}")
            resultados[nome] = f"Erro: {erro}"
        else:
            print(f"✅ {valor}")
            resultados[nome] = valor
    
    return resultados

def debug_oid(ip, oid):
    """Faz debug completo de uma OID específica"""
    
    print(f"\n🔍 DEBUG OID: {oid}")
    print(f"IP: {ip}")
    print("-" * 70)
    
    client = BrotherSNMPClient(ip, timeout=30)
    
    # 1. Obter resposta RAW
    print("1. Obtendo resposta RAW...")
    raw_data, raw_err = client.get_raw(oid)
    
    if raw_err:
        print(f"❌ Erro RAW: {raw_err}")
        return
    
    print(f"✅ Resposta RAW ({len(raw_data)} bytes):")
    print(f"   Hex: {raw_data.hex()[:100]}...")
    
    # 2. Analisar resposta
    print("\n2. Analisando resposta...")
    valor, erro = client.get(oid)
    
    if erro:
        print(f"❌ Erro análise: {erro}")
    else:
        print(f"✅ Valor interpretado: {valor}")
        
        # Tentar converter para número se possível
        try:
            num = int(valor)
            print(f"   Como número: {num:,}")
        except:
            print("   (Não é um número)")
    
    # 3. Tentar interpretar manualmente
    print("\n3. Análise manual dos bytes:")
    if len(raw_data) > 50:
        # Procurar por dados interessantes nos últimos bytes
        tail = raw_data[-20:]
        print(f"   Últimos 20 bytes: {tail.hex()}")
        
        # Tentar interpretar como inteiro de 4 bytes (Counter32)
        if len(tail) >= 4:
            for i in range(len(tail) - 3):
                potential_int = struct.unpack('>I', tail[i:i+4])[0]
                print(f"   Bytes {i}-{i+3}: {potential_int:,} (0x{tail[i:i+4].hex()})")
    
    print("-" * 70)

def main():
    """Função principal"""
    
    print("=" * 70)
    print("DEBUGGER SNMP PARA IMPRESSORAS BROTHER")
    print("=" * 70)
    
    # IP da sua impressora
    IP = "192.168.15.77"  # ALTERE AQUI!
    
    while True:
        print(f"\nIP atual: {IP}")
        print("\nMenu:")
        print("  1. Testar todas OIDs Brother")
        print("  2. Debug de OID específica")
        print("  3. Mudar IP")
        print("  4. Teste rápido de conexão")
        print("  5. Sair")
        
        opcao = input("\nOpção: ").strip()
        
        if opcao == "1":
            resultados = testar_brother_especifico(IP)
            
            # Resumo
            print("\n" + "=" * 70)
            print("RESUMO:")
            if "Contador Total (Brother)" in resultados:
                contador = resultados["Contador Total (Brother)"]
                if contador.isdigit():
                    print(f"📊 Total de páginas: {int(contador):,}")
                else:
                    print(f"📊 Total de páginas: {contador}")
            
            if "Status" in resultados:
                status = resultados["Status"]
                status_codes = {
                    "3": "✅ OK",
                    "4": "⚠️  AVISO", 
                    "5": "❌ ERRO",
                    "6": "⏸️  PAUSADA"
                }
                print(f"📈 Status: {status_codes.get(status, status)}")
        
        elif opcao == "2":
            oid = input("\nDigite a OID (ex: .1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0): ").strip()
            if oid:
                debug_oid(IP, oid)
        
        elif opcao == "3":
            novo_ip = input("\nNovo IP: ").strip()
            if novo_ip:
                IP = novo_ip
                print(f"IP alterado para: {IP}")
        
        elif opcao == "4":
            print(f"\nTestando conexão básica com {IP}...")
            client = BrotherSNMPClient(IP)
            valor, erro = client.get("1.3.6.1.2.1.1.1.0")
            
            if erro:
                print(f"❌ Falha: {erro}")
            else:
                print(f"✅ Sucesso!")
                print(f"   Sistema: {valor[:100]}...")
        
        elif opcao == "5":
            print("\n👋 Encerrando...")
            break
        
        else:
            print("\n❌ Opção inválida!")
        
        input("\nPressione Enter para continuar...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrompido pelo usuário")
    except Exception as e:
        print(f"\n❌ Erro: {e}")