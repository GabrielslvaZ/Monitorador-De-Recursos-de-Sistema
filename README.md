# Monitorador de Recursos de Sistema

## Sobre o projeto

O Monitorador de Recursos de Sistema permite compartilhar e visualizar, por meio de um servidor intermediário, informações de um computador conectado, como uso de CPU, memória, disco e bateria.

## Como executar um teste local

É necessário ter Python instalado. No terminal, entre na pasta do projeto e instale as dependências:

```bash
python -m pip install -r requirements.txt
```

No Linux, se o comando `python` não estiver disponível, use `python3` nos comandos abaixo.

1. Em um terminal, inicie o servidor e mantenha-o em execução:

   ```bash
   python server.py
   ```

2. Em dois outros terminais, inicie duas instâncias do cliente:

   ```bash
   python client.py
   ```

3. Nas duas instâncias, informe o IP da máquina onde o servidor está sendo executado.
4. Em uma instância, escolha **Register as Sharer** e informe um username.
5. Na outra, escolha **Request Sharer Data** e informe o mesmo username.

Para descobrir o IP da máquina que está executando o servidor, use `ipconfig` no Windows ou `ip addr` no Linux. É necessário informar esse IP no cliente; se o servidor estiver no mesmo computador usado para o teste, informe o IP desse computador. Em testes entre máquinas diferentes, ambas precisam conseguir se comunicar pela rede.

## Este projeto é uma melhoria!

Este trabalho é uma melhoria de um projeto já existente. Foram aprimorados o protocolo de comunicação entre cliente e servidor, o tratamento de conexões e o funcionamento da interface, preservando a proposta original de compartilhar e visualizar recursos do sistema.
