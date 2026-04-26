# CSV → EDI Converter

Conversor de arquivos CSV para formatos EDI padrão (X12, EDIFACT, Personalizado).

## Como usar

### Opção 1 – Gerar o .EXE (recomendado para Windows)

1. Instale o Python 3.8+ em https://www.python.org/downloads/
   - ⚠️ Marque **"Add Python to PATH"** durante a instalação

2. Dê duplo clique em **`GERAR_EXE.cmd`**

3. Aguarde — o `.exe` será criado em `dist\CSV_para_EDI.exe`

4. Copie o `.exe` para qualquer lugar e execute sem precisar do Python

---

### Opção 2 – Executar direto pelo Python

```
python csv_to_edi.py
```

---

## Como funciona o programa

1. **Aba Arquivos**: selecione o CSV de entrada e defina onde salvar o EDI
2. Clique **Carregar CSV** para ver os dados na tabela
3. Clique **Converter para EDI** para gerar o arquivo
4. **Aba Configurações**: escolha o formato (X12, EDIFACT ou Personalizado) e ajuste separadores/identificadores
5. **Aba Pré-visualização**: confira o EDI gerado antes de salvar

---

## Formatos suportados

| Formato | Separador padrão | Terminador | Uso típico |
|---|---|---|---|
| X12 (ANSI) | `*` | `~` | EUA, importação/exportação |
| EDIFACT | `+` | `'` | Europa, padrão ONU |
| Personalizado | `\|` | nova linha | Layouts livres |

---

## Arquivo de exemplo

Use `exemplo_pedidos.csv` para testar o conversor.

---

## Requisitos (apenas para rodar via Python)

- Python 3.8 ou superior
- Tkinter (incluso no Python padrão)
- Para gerar o .exe: PyInstaller (instalado automaticamente pelo `GERAR_EXE.cmd`)
