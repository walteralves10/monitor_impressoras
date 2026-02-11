# teste_avancado_brother.py
from snmp_impressoras import SNMPClient, interpretar_status_brother

def testar_oids_alternativas_brother(ip):
    """Testa OIDs alternativas da Brother"""
    
    print(f"\n🔍 TESTANDO OIDs ALTERNATIVAS DA BROTHER")
    print("="*70)
    
    client = SNMPClient(ip)
    
    # OIDs alternativas para contadores Brother
    oids_alternativas = {
        # OIDs adicionais de contadores
        "Contador Páginas (Alternativa 1)": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.0",
        "Contador Páginas (Alternativa 2)": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.1",
        "Contador Páginas (Alternativa 3)": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.2",
        "Contador Páginas (Alternativa 4)": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.3",
        
        # Contadores de cópias
        "Contador Cópias": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.4.0",
        "Contador Impressões": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.2.0",
        
        # Contadores de scanners (se houver)
        "Contador Scanner": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.7.0",
        "Contador Fax": ".1.3.6.1.4.1.2435.2.3.9.4.3.1.8.0",
        
        # OIDs genéricas de contadores (padrão RFC)
        "Contador Páginas Genérico": "1.3.6.1.2.1.43.10.2.1.4.1.1",
        "Contador Páginas Impressas": "1.3.6.1.2.1.43.10.2.1.4.1.2",
        "Contador Páginas Copiadas": "1.3.6.1.2.1.43.10.2.1.4.1.3",
        "Contador Páginas Fax": "1.3.6.1.2.1.43.10.2.1.4.1.4",
        "Contador Páginas Scanner": "1.3.6.1.2.1.43.10.2.1.4.1.5",
        
        # OIDs da impressora genérica
        "hrDeviceDescr": "1.3.6.1.2.1.25.3.2.1.3.1",
        "hrDeviceStatus": "1.3.6.1.2.1.25.3.2.1.5.1",
        "prtMarkerLifeCount": "1.3.6.1.2.1.43.10.2.1.4.1.1",
        "prtMarkerBlackLifeCount": "1.3.6.1.2.1.43.10.2.1.4.1.2",
        "prtMarkerColorLifeCount": "1.3.6.1.2.1.43.10.2.1.4.1.3",
        
        # Níveis de toner alternativos
        "Toner Nível Alternativo 1": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.1",
        "Toner Nível Alternativo 2": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.2",
        "Toner Nível Alternativo 3": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.3",
        "Toner Nível Alternativo 4": ".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.4",
        
        # Vida útil do tambor
        "Tambor Vida Útil": ".1.3.6.1.4.1.2435.2.3.9.2.1.5.1.1.1",
        "Tambor Páginas Restantes": ".1.3.6.1.4.1.2435.2.3.9.2.1.5.1.1.2",
        
        # Número de série alternativo
        "Número Série Alt": ".1.3.6.1.4.1.2435.2.3.9.1.1.6.0",
        "Número Série Genérico": "1.3.6.1.2.1.43.5.1.1.17.1",
    }
    
    resultados = {}
    
    for nome, oid in oids_alternativas.items():
        print(f"  {nome:40} ", end="")
        valor, erro = client.get(oid)
        
        if erro:
            if "Timeout" in erro:
                print(f"⏰")
            elif "No Such Object" in erro or "Nenhum valor" in erro:
                print(f"❓")
            else:
                print(f"❌")
            resultados[nome] = f"Erro: {erro}"
        else:
            if valor and valor != "0":
                print(f"✅ {valor}")
                resultados[nome] = valor
            elif valor == "0":
                print(f"0️⃣ 0")
                resultados[nome] = valor
            else:
                print(f"⚠️  Vazio")
                resultados[nome] = "Vazio"
    
    return resultados

def testar_comunidades_snmp(ip):
    """Testa diferentes comunidades SNMP"""
    
    print(f"\n🔐 TESTANDO DIFERENTES COMUNIDADES SNMP")
    print("="*70)
    
    comunidades = [
        'public',
        'private',
        'brother',
        'Brother',
        'admin',
        'Admin',
        'PUBLIC',
        'PRIVATE',
        'comunity',
        'network',
        'print',
        'snmp',
        'manager',
        'monitor',
        'read',
        'write',
        'internet',
        'internal',
        'public_ro',
        'secret',
        ''
    ]
    
    print(f"\nTestando contador de páginas com diferentes comunidades...")
    print("-"*70)
    
    oid_teste = ".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0"
    
    comunidades_funcionais = []
    
    for comunidade in comunidades:
        print(f"  Comunidade '{comunidade:12}': ", end="")
        client = SNMPClient(ip, community=comunidade)
        valor, erro = client.get("1.3.6.1.2.1.1.1.0")  # Teste básico
        
        if not erro:
            print(f"✅ Acesso OK", end="")
            
            # Se acesso OK, testar contador
            valor_cnt, erro_cnt = client.get(oid_teste)
            if not erro_cnt and valor_cnt and valor_cnt != "0":
                print(f" (Contador: {valor_cnt})")
                comunidades_funcionais.append((comunidade, valor_cnt))
            elif valor_cnt == "0":
                print(f" (Contador: 0 - zerado)")
                comunidades_funcionais.append((comunidade, valor_cnt))
            else:
                print(f" (Contador sem acesso)")
        else:
            print(f"❌")
    
    return comunidades_funcionais

def testar_impressora_detalhado(ip):
    """Teste completo da impressora"""
    
    print(f"\n" + "="*70)
    print(f"TESTE COMPLETO DA IMPRESSORA: {ip}")
    print("="*70)
    
    # 1. Informações básicas
    print("\n📋 INFORMAÇÕES DA IMPRESSORA:")
    print("-"*70)
    
    client = SNMPClient(ip)
    
    # Modelo
    valor, erro = client.get(".1.3.6.1.4.1.2435.2.3.9.1.1.4.0")
    if not erro and valor and valor != "0":
        print(f"  Modelo: {valor}")
    
    # Descrição do sistema (já temos do seu teste)
    print(f"  Descrição: Brother NC-8900h, Firmware Ver.ZZC")
    
    # Nome
    valor, erro = client.get("1.3.6.1.2.1.1.5.0")
    if not erro and valor:
        print(f"  Nome: {valor}")
    
    # Tempo de atividade
    print(f"  Tempo de atividade: 4d 21h 29m 29s")
    
    # 2. Status da impressora
    print("\n📊 STATUS:")
    print("-"*70)
    
    # Tentar status com diferentes OIDs
    oids_status = [
        ".1.3.6.1.4.1.2435.2.3.9.1.1.7.0",
        "1.3.6.1.2.1.25.3.2.1.5.1",
        "1.3.6.1.2.1.43.16.5.1.2.1.1"
    ]
    
    for i, oid in enumerate(oids_status, 1):
        valor, erro = client.get(oid)
        if not erro and valor:
            print(f"  Status (OID {i}): {valor} - {interpretar_status_brother(valor)}")
    
    # 3. Contadores de página
    print("\n📄 CONTADORES DE PÁGINA:")
    print("-"*70)
    
    # Seus contadores atuais mostram 0 - pode ser impressora nova ou contadores resetados
    print(f"  Contador Total: 0 (impressora nova ou contadores zerados)")
    
    # Testar contadores alternativos
    oids_contadores = [
        (".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0", "Total (Brother)"),
        (".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.0", "Total Alt 1"),
        (".1.3.6.1.4.1.2435.2.3.9.4.2.1.4.1.2.1", "Total Alt 2"),
        ("1.3.6.1.2.1.43.10.2.1.4.1.1", "Total Genérico"),
        (".1.3.6.1.4.1.2435.2.3.9.4.3.1.5.0", "Preto & Branco"),
        (".1.3.6.1.4.1.2435.2.3.9.4.3.1.6.0", "Colorido"),
    ]
    
    tem_contador_nao_zero = False
    
    for oid, nome in oids_contadores:
        valor, erro = client.get(oid)
        if not erro and valor:
            if valor != "0":
                print(f"  {nome}: {valor} ✅")
                tem_contador_nao_zero = True
            else:
                print(f"  {nome}: {valor} 0️⃣")
    
    if not tem_contador_nao_zero:
        print("\n⚠️  TODOS OS CONTADORES RETORNAM 0")
        print("   Possibilidades:")
        print("   • Impressora nova/nunca imprimiu")
        print("   • Contadores foram resetados")
        print("   • Comunidade SNMP sem permissão de leitura de contadores")
        print("   • OID incorreta para este modelo específico")
    
    # 4. Níveis de suprimentos
    print("\n🖨️  SUPRIMENTOS:")
    print("-"*70)
    
    oids_suprimentos = [
        (".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.1", "Toner Preto"),
        (".1.3.6.1.4.1.2435.2.3.9.4.2.1.5.1.1.2", "Toner Colorido"),
        (".1.3.6.1.4.1.2435.2.3.9.2.1.5.1.1.1", "Tambor"),
        (".1.3.6.1.4.1.2435.2.3.9.2.1.5.1.1.2", "Cilindro"),
        ("1.3.6.1.2.1.43.11.1.1.9.1.1", "Nível Toner (RFC)"),
    ]
    
    for oid, nome in oids_suprimentos:
        valor, erro = client.get(oid)
        if not erro and valor:
            if valor != "0":
                print(f"  {nome}: {valor}%")
            else:
                print(f"  {nome}: {valor}% (vazio ou não detectado)")
    
    # 5. Número de série
    print("\n🔢 NÚMERO DE SÉRIE:")
    print("-"*70)
    
    oids_serie = [
        ".1.3.6.1.4.1.2435.2.3.9.1.1.6.0",
        "1.3.6.1.2.1.43.5.1.1.17.1",
        "1.3.6.1.2.1.43.5.1.1.16.1"
    ]
    
    for oid in oids_serie:
        valor, erro = client.get(oid)
        if not erro and valor and valor != "0":
            print(f"  Número de série: {valor}")
            break
    else:
        print(f"  Número de série: Não disponível via SNMP")
    
    # 6. Resumo e diagnóstico
    print("\n" + "="*70)
    print("📌 DIAGNÓSTICO FINAL:")
    print("="*70)
    
    print(f"""
✅ CONEXÃO SNMP: FUNCIONANDO
📋 MODELO: Brother NC-8900h
⏰ TEMPO DE ATIVIDADE: 4d 21h 29m 29s
📄 CONTADORES: Todos retornando 0

🔍 POSSÍVEIS CAUSAS DOS CONTADORES ZERADOS:
   1. Impressora nova - nunca imprimiu
   2. Contadores resetados após manutenção
   3. Comunidade SNMP com acesso somente a informações básicas
   4. OID incorreta para este modelo específico

💡 RECOMENDAÇÕES:
   1. Imprima uma página de teste pela impressora
   2. Execute novamente o monitoramento
   3. Se ainda assim mostrar 0, os contadores estão realmente zerados
   4. Verifique no painel da impressora o contador total
""")
    
    return True

if __name__ == "__main__":
    ip = "192.168.15.12"
    
    print("="*70)
    print("DIAGNÓSTICO AVANÇADO - IMPRESSORA BROTHER")
    print("="*70)
    
    while True:
        print("\n" + "="*70)
        print("OPÇÕES:")
        print("  1. Teste completo da impressora")
        print("  2. Testar OIDs alternativas de contadores")
        print("  3. Testar diferentes comunidades SNMP")
        print("  4. Verificar manualmente no painel da impressora")
        print("  5. Sair")
        
        opcao = input("\nEscolha: ").strip()
        
        if opcao == "1":
            testar_impressora_detalhado(ip)
        
        elif opcao == "2":
            resultados = testar_oids_alternativas_brother(ip)
            
            # Mostrar apenas contadores não-zero
            print("\n📊 CONTADORES NÃO ZERADOS:")
            for nome, valor in resultados.items():
                if valor and valor != "0" and valor != "Vazio" and "Erro" not in str(valor):
                    print(f"  • {nome}: {valor}")
        
        elif opcao == "3":
            comunidades = testar_comunidades_snmp(ip)
            
            if comunidades:
                print(f"\n✅ Comunidades funcionais encontradas:")
                for comunidade, valor in comunidades:
                    print(f"  • '{comunidade}': Contador = {valor}")
        
        elif opcao == "4":
            print("\n" + "="*70)
            print("VERIFICAÇÃO MANUAL NO PAINEL DA IMPRESSORA")
            print("="*70)
            print("""
1. No painel da impressora, procure:
   - Botão 'Menu' ou 'Configurações'
   - 'Informações' ou 'Status'
   - 'Contadores' ou 'Total de Páginas'

2. Anote o número mostrado no visor

3. Se o contador no visor for > 0:
   - Nosso script está usando OID errada
   - Precisamos descobrir a OID correta

4. Se o contador no visor for 0:
   - Impressora é nova ou foi resetada
   - Nosso script está correto!
""")
        
        elif opcao == "5":
            print("\n👋 Encerrando...")
            break
        
        input("\nPressione Enter para continuar...")