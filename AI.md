# IA local no Z Flow Studio

Os módulos são opcionais. As legendas manuais, a importação de SRT e WebVTT e a exportação funcionam sem eles. Para a instalação use Python 3.12 de 64 bits, FFmpeg e o ambiente virtual do projeto. Reserve alguns GB livres para pacotes, modelos e arquivos temporários. O tempo de geração depende da CPU e da memória. Não é necessária conta paga ou chave de IA.

## Preparar

Use uma versão do código que contenha `setup_ai.py`. Se você iniciou pelo instalador do Windows e a pasta instalada não traz esse arquivo, baixe a revisão atual do repositório, extraia em uma nova pasta e siga as instruções do README para iniciar essa versão. Preserve a sua pasta de dados anterior e mantenha apenas uma instância ativa.

No Windows, execute `Iniciar.bat` uma vez para instalar as dependências principais. Encerre o servidor com Ctrl+C. No PowerShell aberto na pasta do projeto, escolha os módulos abaixo.

### Transcrição

```powershell
.\.venv\Scripts\python.exe setup_ai.py legendas
```

O instalador baixa o [faster-whisper](https://pypi.org/project/faster-whisper/1.2.1/) e o modelo multilíngue [Tiny](https://huggingface.co/Systran/faster-whisper-tiny), testa a abertura na CPU e registra a pasta dos pesos em `ZFLOW_WHISPER_MODEL` no arquivo privado `.env`. Guarde o cache local do Hugging Face. No Windows, uma falha ao carregar a biblioteca do CTranslate2 pode exigir o redistribuível Microsoft Visual C++ x64.

### Sugestões de texto

1. Instale o [Ollama](https://ollama.com/download) e feche a instância da bandeja se ela já estiver rodando.
2. Em um PowerShell, inicie o servidor com os recursos de nuvem desativados. Deixe a janela aberta enquanto usar a geração.

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_HOST = '127.0.0.1:11434'
ollama serve
```

3. Em outra janela, na pasta do projeto, execute o comando abaixo.

```powershell
.\.venv\Scripts\python.exe setup_ai.py texto
```

O instalador consulta o Ollama local, baixa [Qwen 2.5 de 0,5 bilhão de parâmetros](https://ollama.com/library/qwen2.5:0.5b) caso necessário e grava `ZFLOW_OLLAMA`. Os pesos permanecem no armazenamento do Ollama. Para preparar os dois módulos no mesmo comando, use `setup_ai.py ambos`.

Em Linux ou macOS, use o Python da virtualenv do projeto, por exemplo `.venv/bin/python setup_ai.py ambos`. Use `OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve` para iniciar o serviço caso esteja parado. A instância que realmente atende a porta precisa ter recebido essa configuração. Consulte o [modo exclusivamente local](https://docs.ollama.com/faq).

## Usar e conferir

Reinicie o Z Flow com o mesmo ambiente Python. No Estúdio, escolha um original com áudio, abra **Legendas**, selecione português ou detecção automática e clique em **Transcrever**. Revise palavras e horários antes de exportar. Na seção de inteligência artificial, forneça a transcrição e solicite um rascunho local. Confira nomes, afirmações e idioma. Os modelos compactos priorizam economia de recursos, e a resposta pode conter erros. Se o modelo demorar mais de 120 segundos, reduza a entrada e confira o processo local.

A instalação consulta os repositórios de pacotes e modelos pela internet. O código de preparação não lê vídeos. O reconhecimento usa pesos locais, a geração chama o endereço de loopback e os testes não enviam conteúdo para redes sociais. Não exponha a porta do Ollama na internet. Mantenha o modo de nuvem desligado e não use nomes de modelos remotos. Para desativar um módulo, remova apenas a variável correspondente do arquivo privado e reinicie o aplicativo. O instalador preserva valores diferentes já configurados.

## Teste real de integração

Com ambos os módulos instalados, Ollama ativo e `espeak-ng` disponível no PATH, execute `python test_ai_live.py` na virtualenv. Por exemplo, em Ubuntu, instale `sudo apt-get install ffmpeg espeak-ng`. O teste usa uma pasta temporária, sintetiza uma fala brasileira, monta um MP4, registra uma conta efêmera e exercita os endpoints autenticados de upload, transcrição e geração. Verifica marcações de tempo, parte do vocabulário e retorno textual. A saída não mede a precisão geral nem substitui revisão humana.

A automação em GitHub Actions executa esse teste somente em repositório público e em push na main que altere os arquivos de preparação, teste ou o próprio fluxo. Usa um executor Linux padrão, sem segredos personalizados ou artefatos enviados. O limite é de 12 minutos. A [franquia para executores padrão públicos](https://docs.github.com/en/actions/concepts/billing-and-usage) não inclui hospedagem do estúdio. Falhas de rede nos registries ou ausência de modelos impedem validar a integração.

No Windows, `test_ai_live.py` também aceita o pacote aberto `espeakng[loader]` no mesmo ambiente virtual para sintetizar a amostra, sem instalação global do executável `espeak-ng`.

