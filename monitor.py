import os
import json
import requests
from bs4 import BeautifulSoup
import google.generativeai as genai

# Configurações
genai.configure(api_key=os.environ["GEMINI_API_KEY"])
NTFY_TOPIC = os.environ["NTFY_TOPIC"]
ARQUIVO_DADOS = "concursos.json"

# URLs para monitorar (Ex: PCI Concursos PB e Engenharia Mecânica)
URLS = [
    "https://www.pciconcursos.com.br/concursos/nordeste/",
    "https://www.pciconcursos.com.br/cargos/engenharia-mecanica"
]

def coletar_textos():
    texto_bruto = ""
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in URLS:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(resp.text, "html.parser")
            # Pega os links e títulos principais da página
            for item in soup.find_all(["a", "div"], class_=["ca", "da"]):
                texto_bruto += item.get_text(" ", strip=True) + "\n"
        except Exception as e:
            print(f"Erro ao acessar {url}: {e}")
    return texto_bruto[:30000] # Limite de segurança

def filtrar_com_ia(texto):
    model = genai.GenerativeModel("gemini-2.5-flash")
    prompt = f"""
    Analise a lista de concursos abaixo e extraia APENAS oportunidades reais e relevantes para este perfil:
    1. Categoria "Engenharia Mecânica": Nível superior em Engenharia Mecânica (qualquer lugar do Brasil).
    2. Categoria "Paraíba": Qualquer concurso ou pré-edital na Paraíba (PB) ou João Pessoa (nível médio ou superior).
    3. Categoria "Geral": Grandes concursos nacionais de Nível Médio ou Superior qualquer área.

    Retorne ESTRITAMENTE um array JSON válido (sem markdown ```json) neste formato:
    [
      {{
        "id": "nome-unico-do-orgao-ano",
        "orgao": "Nome do Órgão",
        "categoria": "Engenharia Mecânica" ou "Paraíba" ou "Geral",
        "cargo": "Resumo dos cargos e escolaridade",
        "salario": "Valor ou 'A definir'",
        "prazo": "Data limite ou 'Previsto'",
        "status": "Aberto" ou "Previsto"
      }}
    ]
    Dados coletados:
    {texto}
    """
    resposta = model.generate_content(prompt)
    limpo = resposta.text.replace("```json", "").replace("```", "").strip()
    return json.loads(limpo)

def main():
    # Carrega histórico para não repetir alertas
    if os.path.exists(ARQUIVO_DADOS):
        with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
            antigos = json.load(f)
    else:
        antigos = []

    ids_antigos = {c["id"] for c in antigos}
    texto = coletar_textos()
    novos_filtrados = filtrar_com_ia(texto)

    novidades = [c for c in novos_filtrados if c["id"] not in ids_antigos]

    if novidades:
        # Envia notificação push para o celular
        for nov in novidades:
            msg = f"🚨 {nov['orgao']} ({nov['categoria']})\nCargo: {nov['cargo']}\nSalário: {nov['salario']} | Prazo: {nov['prazo']}"
            requests.post(f"[https://ntfy.sh/](https://ntfy.sh/){NTFY_TOPIC}", data=msg.encode("utf-8"))
        
        # Atualiza o banco JSON do aplicativo
        atualizados = novidades + antigos
        with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
            json.dump(atualizados, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
