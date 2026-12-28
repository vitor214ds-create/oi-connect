# Inicialização local gratuita no Windows

Estes scripts opcionais iniciam o servidor, o worker e o Ollama local no logon do usuário. A instalação deve conter `.venv`, `tools/ffmpeg/bin/ffmpeg.exe` e `ffprobe.exe`. Para usar Ollama, coloque o executável em `tools/ollama/ollama.exe`, configure `ZFLOW_OLLAMA` no `.env` privado e mantenha os modelos em `models/ollama`. Nenhum serviço pago é necessário.

Na pasta instalada, execute `Criar-Atalhos.ps1` no PowerShell. O script cria o atalho da pasta Inicializar e os atalhos Abrir, Reiniciar, Diagnóstico, Configurar redes sociais e Parar na área de trabalho. `Install-Autostart.ps1` instala somente o atalho de início automático. `Desativar-Autostart.ps1` o remove. A inicialização ocorre depois do logon, não durante a tela de entrada do Windows.

O atalho executa `Start-Local.ps1` em segundo plano. `local_controller.py` mantém uma trava para impedir instâncias duplicadas, supervisiona o servidor, reinicia após falhas, registra `runtime/servidor.log` e faz cópia diária local do banco quando o servidor está parado. O worker do aplicativo recoloca tarefas interrompidas na fila ao iniciar. O comando `stop` encerra pelo arquivo de controle; `restart` pede uma reinicialização supervisionada. O Ollama usa somente `127.0.0.1:11434` e `OLLAMA_NO_CLOUD=1`.

Confira `http://127.0.0.1:8000/api/health` e exija `server`, `worker` e `ffmpeg` iguais a `true`. Mantenha o computador ligado, sem suspensão, para executar agendamentos. Um atalho presente não prova a operação após reinicialização; observe um logon real e confira o log. Não exponha a porta 8000 à internet. Guarde `.env`, banco e backups fora do Git.

Os testes `python -m unittest test_local_controller` verificam trava e política de backup no Windows. Testes de postagem em redes continuam simulados até que contas e permissões sejam autorizadas.

