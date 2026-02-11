# testar_contadores_reais.py
from snmp_impressoras import SNMPClient

def testar_todos_contadores(ip):
    """Testa todas as OIDs de contador possíveis"""
    
    print(f"\n📊 TESTANDO CONTADORES DA IMPRESSORA: {ip}")
    print("=" * 70)
    
    client = SNMPClient(ip)
    
    # Lista completa de OIDs de contador
    oids_contador = [
        # OIDs que já funcionaram
        ("Contador Genérico (funcionou)", "1.3.6.1.2.1.43.10.2.1.4.1.1"),
        
        # OIDs padrão RFC
        ("prtMarkerLifeCount", "1.3.6.1.2.1.43.10.2.1.4.1.1"),
        ("prtMarkerBlackLifeCount", "1.3.6.1.2.1.43.10.2.1.4.1.2"),
        ("prtMarkerColorLifeCount", "1.3.6.1.2.1.43.10.2.1.4.1.3"),
        ("prtMarkerDuplexLifeCount", "1.3.6.1.2.1.43.10.2.1.4.1.4"),
        ("prtMarkerMonoLifeCount", "1.3.6.1.2.1.43.10.2.1.4.1.5"),
        ("prtMarkerTotalLifeCount", "1.3.6.1.2.1.43.10.2.1.4.1.6"),
        
        # OIDs Brother (contadores de página)
        ("Brother Total Páginas", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0"),
        ("Brother PB", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.5.0"),
        ("Brother Color", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.6.0"),
        
        # OIDs Brother alternativas
        ("Brother Alt 1", ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.0"),
        ("Brother Alt 2", ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.1"),
        ("Brother Alt 3", ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.2"),
        
        # OIDs de cópias e impressões
        ("Brother Cópias", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.4.0"),
        ("Brother Impressões", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.2.0"),
        
        # OIDs de scanner/fax
        ("Brother Scanner", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.7.0"),
        ("Brother Fax", ".1.3.6.1.4.1.2435.2.3.9.4.3.1.8.0"),
        
        # OIDs genéricas adicionais
        ("HR Device Counter", "1.3.6.1.2.1.25.3.2.1.5.1"),
        ("Printer Counter", "1.3.6.1.2.1.43.5.1.1.14.1"),
        ("Total Pages", "1.3.6.1.2.1.43.8.2.1.10.1"),
        
        ("Loc ", "1.3.6.1.2.1.43.8.2.1.10.1"),
        ("Loc ", "1.3.6.1.2.1.43.8.2.1.10.1"),
        ("Loc ", "1.3.6.1.2.1.43.8.2.1.10.1"),
    ]
    
    resultados = {}
    
    for nome, oid in oids_contador:
        print(f"\n🔍 Testando: {nome}")
        print(f"   OID: {oid}")
        
        valor, erro = client.get(oid)
        
        if erro:
            print(f"   ❌ Erro: {erro}")
        else:
            print(f"   ✅ Resposta: {valor}")
            
            # Tentar converter para número se for hexadecimal
            if isinstance(valor, str) and valor.startswith("Counter32:"):
                hex_val = valor.split(":")[1].strip()
                try:
                    dec_val = int(hex_val, 16)
                    print(f"   📊 Decimal: {dec_val:,} páginas")
                    resultados[nome] = dec_val
                except:
                    pass
            elif valor.isdigit():
                print(f"   📊 Valor: {int(valor):,} páginas")
                resultados[nome] = int(valor)
    
    # Mostrar resumo
    print("\n" + "=" * 70)
    print("📈 RESUMO DOS CONTADORES ENCONTRADOS:")
    print("=" * 70)
    
    for nome, valor in resultados.items():
        print(f"   {nome:30}: {valor:>10,} páginas")
    
    return resultados

if __name__ == "__main__":
    ip = "192.168.15.12"
    resultados = testar_todos_contadores(ip)
    
    if resultados:
        print("\n✅ Contador real da impressora encontrado!")
        maior_contador = max(resultados.values())
        print(f"\n🎯 MAIOR CONTADOR: {maior_contador:,} páginas")
        print(f"   Este deve ser o total real de páginas!")
    else:
        print("\n❌ Nenhum contador válido encontrado!")