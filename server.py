import socket
import threading
import time


compartilhadores = {}
compartilhadores_lock = threading.Lock()


def send_line(client_socket, message):
    client_socket.sendall(f"{message}\n".encode("utf-8"))


def read_line(client_reader):
    return client_reader.readline().rstrip("\r\n")


def handle_client(client_socket):
    client_reader = client_socket.makefile("r", encoding="utf-8")
    username = None
    try:
        option = read_line(client_reader)
        print("sent option: ", option)

        if option == '1':
            send_line(client_socket, "Envie seu username:")
            username = read_line(client_reader).strip()
            print("Received username:", username)
            with compartilhadores_lock:
                username_in_use = username in compartilhadores
                if not username_in_use:
                    compartilhadores[username] = {
                        'socket': client_socket,
                        'dados': ''
                    }

            if username_in_use:
                send_line(client_socket, "Username já utilizado! Tente novamente.")
                return

            send_line(client_socket, "sucesso!")
            while True:
                data = read_line(client_reader)
                if not data:
                    print(f"O usuário {username} desconectou.")
                    break

                with compartilhadores_lock:
                    sharer = compartilhadores.get(username)
                    if sharer is None or sharer['socket'] is not client_socket:
                        break
                    sharer['dados'] = data

        elif option == '2':
            send_line(client_socket, "Envie seu username:")
            username = read_line(client_reader).strip()
            print("Received username:", username)

            with compartilhadores_lock:
                sharer = compartilhadores.get(username)

            if sharer is None:
                send_line(client_socket, "Username não encontrado.")
                return

            send_line(client_socket, f"Conectado ao compartilhador {username}. Aguardando dados...")
            while True:
                with compartilhadores_lock:
                    sharer = compartilhadores.get(username)
                    if sharer is None:
                        break
                    data = sharer['dados']

                if data:
                    send_line(client_socket, data)
                time.sleep(5)
        else:
            send_line(client_socket, "Opção inválida.")
    except (OSError, UnicodeError) as error:
        print(f"Erro na conexão: {error}")
    finally:
        with compartilhadores_lock:
            sharer = compartilhadores.get(username)
            if sharer is not None and sharer['socket'] is client_socket:
                compartilhadores.pop(username, None)

        client_reader.close()
        client_socket.close()



# Configuração do servidor
server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server_socket.bind(('0.0.0.0', 12345))
server_socket.listen(5)
print("Servidor escutando na LAN...")

try:
    while True:
        client_socket, addr = server_socket.accept()
        print(f"Conexão de {addr}")
        client_handler = threading.Thread(
            target=handle_client,
            args=(client_socket,),
            daemon=True,
        )
        client_handler.start()
except KeyboardInterrupt:
    print("\nServidor encerrado pelo usuário.")
finally:
    server_socket.close()
