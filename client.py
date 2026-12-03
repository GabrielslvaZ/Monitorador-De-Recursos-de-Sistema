import flet as ft
import socket
import psutil
import threading

def send_line(client_socket, message):
    client_socket.sendall(f"{message}\n".encode("utf-8"))


def read_line(client_reader):
    return client_reader.readline().rstrip("\r\n")


def connect_to_server(server_host):
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client_socket.connect((server_host, 12345))
        client_reader = client_socket.makefile("r", encoding="utf-8")
    except OSError:
        client_socket.close()
        raise
    return client_socket, client_reader


def close_connection(client_socket, client_reader):
    try:
        client_reader.close()
    finally:
        client_socket.close()


def get_system_data():
    cpu_usage = psutil.cpu_percent(interval=1)
    ram_usage = psutil.virtual_memory().percent
    disk_usage = psutil.disk_usage('/')
    total_disk = disk_usage.total / (1024 ** 3)
    used_disk = disk_usage.used / (1024 ** 3)
    percent_disk = disk_usage.percent
    battery = psutil.sensors_battery()
    if battery:
        battery_percent = battery.percent
        is_plugged = battery.power_plugged
    else:
        battery_percent = 100.0
        is_plugged = True
     
    return f"{cpu_usage}|{ram_usage}|{battery_percent}|{total_disk}|{used_disk}|{percent_disk}|{is_plugged}"

def register_as_sharer(client_socket, client_reader, username, output_text, stop_event):
    try:
        send_line(client_socket, "1")
        response1 = read_line(client_reader)
        if not response1:
            raise ConnectionError("O servidor encerrou a conexão.")

        send_line(client_socket, username)
        response2 = read_line(client_reader)

        if "sucesso" not in response2:
            output_text.value = "Falha ao registrar o username. Tente novamente.\n"
            output_text.update()
            return

        output_text.value = "Você agora está compartilhando seus dados do sistema...\n"
        output_text.update()
        while not stop_event.is_set():
            system_data = get_system_data()
            send_system_data(client_socket, system_data, output_text)
            if stop_event.wait(5):
                break

        output_text.value = "Compartilhamento interrompido.\n"
        output_text.update()
    except (OSError, UnicodeError, ConnectionError) as error:
        output_text.value = f"Conexão encerrada: {error}\n"
        output_text.update()
    finally:
        close_connection(client_socket, client_reader)

def send_system_data(client_socket, system_data, output_text):
    send_line(client_socket, system_data)
    output_text.value = f"Enviando: {system_data}\n"
    output_text.update()


def request_sharer_data(client_socket, client_reader, sharer_username):
    send_line(client_socket, "2")
    response1 = read_line(client_reader)
    print("Response after sending '2':", response1)
    if not response1:
        raise ConnectionError("O servidor encerrou a conexão.")

    send_line(client_socket, sharer_username)
    response2 = read_line(client_reader)
    print("Response after sending username:", response2)
    if not response2:
        raise ConnectionError("O servidor encerrou a conexão.")
    return response2.startswith("Conectado ao compartilhador"), response2

def main(page: ft.Page):
    page.title = "System Data Sharing Client"
    page.vertical_alignment = ft.VerticalAlignment.CENTER
    page.horizontal_alignment = ft.alignment.center
    page.theme_mode = ft.ThemeMode.DARK

    server_host = None
    pending_view_connection = None
    active_view_socket = None

    def app_bar(title, show_back=False):
        return ft.AppBar(
            title=ft.Text(title),
            bgcolor=ft.colors.SURFACE_VARIANT,
            leading=(
                ft.IconButton(
                    icon=ft.icons.ARROW_BACK,
                    on_click=go_back,
                )
                if show_back
                else None
            ),
        )

    def close_active_view():
        nonlocal active_view_socket
        if active_view_socket is None:
            return
        try:
            active_view_socket.shutdown(socket.SHUT_RDWR)
        except OSError as error:
            print(f"Erro ao encerrar a visualização: {error}")
        active_view_socket = None

    def go_back(_):
        if page.route == "/show_data":
            close_active_view()
        if len(page.views) > 1:
            page.go(page.views[-2].route)
        else:
            page.go("/")
    
    cpu_text = ft.Text("40%", font_family="Space Grotesk", weight=ft.FontWeight.BOLD, size=20)
    ram_text = ft.Text("60%", font_family="Space Grotesk", weight=ft.FontWeight.BOLD, size=20)
    battery_text = ft.Text("100%", font_family="Space Grotesk", weight=ft.FontWeight.BOLD, size=20)
    disk_total_text = ft.Text("0", font_family="Space Grotesk")
    disk_usage_text = ft.Text("0", font_family="Space Grotesk")
    disk_percent_text = ft.Text("50", font_family="Space Grotesk", weight=ft.FontWeight.BOLD, size=20)
    battery_plug_text = ft.Text("True", font_family="Space Grotesk", size=15)
    battery_status_icon = ft.Icon(name=ft.icons.BATTERY_CHARGING_FULL, color=ft.colors.WHITE)

    def create_initial_view():
        return ft.View(
            "/",
            [
                app_bar("MSI de Probe"),

                ft.Row(
                    [
                        ft.Container(
                            width=400,
                            height=400,
                            content=ft.Image(src="home.png"),
                        ),
                        ft.Column(
                            [
                                ft.Column(
                                    [
                                        ft.Text(
                                            "Bem-vindo ao MSI de Probe!",
                                            size=30,
                                            weight=ft.FontWeight.BOLD,
                                            color=ft.colors.BLUE,
                                            font_family="Space Grotesk",
                                        ),
                                        ft.Text(
                                            "Compartilhe seus dados de sistema com outros usuários ou solicite dados de outros usuários.",
                                            size=15,
                                            color=ft.colors.WHITE,
                                            width=400,
                                            no_wrap=False,
                                            text_align=ft.TextAlign.RIGHT,
                                        ),
                                    ]
                                ),
                            ]
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),

                ft.ElevatedButton("Iniciar", on_click=lambda _: page.go("/server_ip")),
            ],
            vertical_alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def route_change(_):
        nonlocal active_view_socket, pending_view_connection

        if not page.views or (len(page.views) == 1 and page.views[0].route is None):
            page.views.clear()
            page.views.append(create_initial_view())

        existing_views = [
            index for index, view in enumerate(page.views)
            if view.route == page.route
        ]
        if existing_views:
            del page.views[existing_views[-1] + 1:]
            page.update()
            return

        if not page.views:
            page.views.append(create_initial_view())

        if page.route == "/":
            page.update()
            return

        if page.route == "/as_sharer":
            username_input = ft.TextField(label="Username", border_color="#0c8ce9", width=500)
            output_text = ft.Text()
            stop_event = threading.Event()
            share_socket = None
            share_reader = None
            
            def on_register_click(e):
                nonlocal share_socket, share_reader
                try:
                    share_socket, share_reader = connect_to_server(server_host)
                except OSError as error:
                    output_text.value = f"Erro ao conectar ao servidor: {error}\n"
                    output_text.update()
                    return

                register_button.disabled = True
                register_button.update()
                stop_button.disabled = False
                stop_button.update()

                def register_in_background():
                    register_as_sharer(
                        share_socket,
                        share_reader,
                        username_input.value,
                        output_text,
                        stop_event,
                    )
                    stop_button.disabled = True
                    stop_button.update()

                threading.Thread(
                    target=register_in_background,
                    daemon=True,
                ).start()

            def on_stop_click(e):
                stop_event.set()
                try:
                    share_socket.shutdown(socket.SHUT_RDWR)
                except OSError as error:
                    print(f"Erro ao interromper o compartilhamento: {error}")
                output_text.value = "Encerrando compartilhamento...\n"
                output_text.update()
            
            register_button = ft.ElevatedButton(
                text="Register as Sharer",
                on_click=on_register_click,
                bgcolor="#0c8ce9",
                width=300,
            )
            stop_button = ft.ElevatedButton(
                text="Parar compartilhamento",
                on_click=on_stop_click,
                bgcolor="#0c8ce9",
                disabled=True,
                width=300,
            )
            page.views.append(
                ft.View(
                    "/as_sharer",
                    [
                        app_bar("Register as Sharer", show_back=True),
                        ft.Container(
                            content=ft.Column(
                                [
                                    username_input,
                                    register_button,
                                    stop_button,
                                    output_text,
                                ],
                                alignment=ft.MainAxisAlignment.CENTER,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=16,
                            ),
                            alignment=ft.alignment.center,
                            expand=True,
                        ),
                    ],
                    vertical_alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        if page.route == "/requester":
            sharer_username_input = ft.TextField(label="Sharer Username", border_color="#0c8ce9", width=500)
            output_text = ft.Text(width=500, text_align=ft.TextAlign.CENTER)
            
            def on_request_click(e):
                nonlocal pending_view_connection
                request_socket = None
                request_reader = None
                try:
                    request_socket, request_reader = connect_to_server(server_host)
                    found, response = request_sharer_data(
                        request_socket,
                        request_reader,
                        sharer_username_input.value,
                    )
                except (OSError, UnicodeError) as error:
                    if request_socket is not None and request_reader is not None:
                        close_connection(request_socket, request_reader)
                    output_text.value = f"Erro ao solicitar dados: {error}\n"
                    output_text.update()
                    return

                if not found:
                    output_text.value = response
                    output_text.update()
                    close_connection(request_socket, request_reader)
                    return

                pending_view_connection = (request_socket, request_reader)
                page.go("/show_data")
            
            request_button = ft.ElevatedButton(
                text="Request Sharer Data",
                on_click=on_request_click,
                bgcolor="#0c8ce9",
                width=300,
            )
            page.views.append(
                ft.View(
                    "/requester",
                    [
                        app_bar("Request Sharer Data", show_back=True),
                        ft.Container(
                            content=ft.Column(
                                [
                                    sharer_username_input,
                                    request_button,
                                    output_text,
                                ],
                                alignment=ft.MainAxisAlignment.CENTER,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=16,
                            ),
                            alignment=ft.alignment.center,
                            expand=True,
                        ),
                    ],
                    vertical_alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        if page.route == "/home":
            sharer_button = ft.ElevatedButton(
                "Register as Sharer",
                on_click=lambda _: page.go("/as_sharer"),
                width=240,
            )
            requester_button = ft.ElevatedButton(
                "Request Sharer Data",
                on_click=lambda _: page.go("/requester"),
                width=240,
            )
            page.views.append(
                ft.View(
                    "/home",
                    [
                        app_bar("Choose Role", show_back=True),
                        ft.Container(
                            content=ft.Column(
                                [sharer_button, requester_button],
                                alignment=ft.MainAxisAlignment.CENTER,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=12,
                            ),
                            alignment=ft.alignment.center,
                            expand=True,
                        ),
                    ],
                )
            )
        if page.route == "/server_ip":
            ip_input = ft.TextField(label="Server IP", width=500, border_color="#0c8ce9")
            alert_text = ft.Text(color=ft.colors.RED)
            
            def submit_ip(ip):
                nonlocal server_host
                ip_value = ip.strip()
                try:
                    with socket.create_connection((ip_value, 12345)):
                        pass
                    server_host = ip_value
                    page.go("/home")
                except OSError as error:
                    alert_text.value = f"Erro ao conectar: {error}"
                    alert_text.update()
                
            submit_button = ft.ElevatedButton("Submit", on_click=lambda _: submit_ip(ip_input.value), bgcolor="#0c8ce9")
            page.views.append(
            ft.View(
                "/server_ip",
                [
                app_bar("Enter Server IP", show_back=True),
                ip_input,
                submit_button,
                alert_text,
                ft.ElevatedButton("Go Home", on_click=lambda _: page.go("/")),
                ],
                vertical_alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
            )
        if page.route == "/show_data":
            if pending_view_connection is None:
                page.go("/requester")
                return

            client_socket, client_reader = pending_view_connection
            pending_view_connection = None
            active_view_socket = client_socket
            output_text = ft.Text()
            disk_progress_bar = ft.ProgressBar(border_radius=4, bar_height=8, value=0, width=410)

            def on_logout(_):
                close_active_view()
                page.go("/home")
            
            battery_plug_status = ft.Container(
                content=ft.Row(
                    controls=[
                        battery_status_icon,
                        battery_plug_text,
                    ],
                ),
                padding=5,
                width=400,
                height=50,
            )
            page.views.append(
            ft.View(
                "/show_data",
                [
                    app_bar("System Data", show_back=True),
                    
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                output_text,
                                disk_percent_text,
                                battery_text,
                                battery_plug_text,
                                cpu_text,
                                ram_text,
                                disk_total_text,
                                disk_usage_text,
                                battery_status_icon,
                            ],
                        ),
                        visible=False
                    ),
                    ft.Stack(
                        [
                            ft.Container(
                                content=ft.Column(
                                    controls=[
                                        ft.Text("CPU Usage", size=15),
                                        cpu_text,
                                    ], 
                                ),
                                width=200,
                                height=100,
                                bgcolor="#293038",
                                left=0, 
                                top=0,
                                border_radius=12,
                                padding=15,
                            ),  
                            ft.Container(
                                content=ft.Column(
                                    controls=[
                                        ft.Text("Memory Usage", size=15),
                                        ram_text,
                                    ],
                                ),
                                width=200,
                                height=100,
                                bgcolor="#293038",
                                left=210,
                                top=0,
                                border_radius=12,
                                padding=15,
                            ),
                            
                            ft.Column(
                                [
                                    ft.Container(
                                        content=ft.Column(
                                            controls=[
                                                ft.Text("Battery Status", size=15),
                                                battery_text,
                                                battery_plug_status,
                                            ],
                                        ),
                                        width=410,
                                        height=150,
                                        bgcolor="#293038",
                                        border_radius=12,
                                        padding=15,
                                    ),
                                    ft.Container(
                                        content=ft.Column(
                                            controls=[
                                                ft.Row(
                                                    controls=[
                                                        ft.Text("Storage", size=15),
                                                        ft.Row(
                                                            controls=[
                                                                disk_usage_text,
                                                                ft.Text("/"),
                                                                disk_total_text,
                                                            ],
                                                            width=200,
                                                        )
                                                    ],
                                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,  # Maximiza o espaço entre os textos
                                                    width=400,
                                                ),
                                                disk_progress_bar,
                                            ],
                                        ),
                                    )
                                ],
                                top=120,
                                left=0,
                            ),
                        ],
                        width=420,
                        height=320,
                    ),
                    ft.ElevatedButton("Logout", on_click=on_logout),
                ],
                vertical_alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
            )
            def receive_data(client_socket, client_reader):
                nonlocal active_view_socket
                try:
                    while True:
                        data = read_line(client_reader)
                        if not data:
                            if page.route == "/show_data":
                                output_text.value = "Conexão encerrada pelo servidor.\n"
                                output_text.update()
                            break

                        cpu, ram, battery, disk_total, disk_used, disk_percent, battery_plug = data.split("|")
                        
                        if battery_plug == "True":
                            battery_plug="Está conectado na tomada"
                            battery_status_icon.name = ft.icons.BATTERY_CHARGING_FULL
                        else:
                            battery_plug="Não está conectado na tomada"
                            battery_status_icon.name = ft.icons.BATTERY_FULL
                        
                        battery_status_icon.update()

                        
                        print(f"CPU: {cpu}%\nRAM: {ram}%\nBATERIA: {battery}%\n[DISCO: {disk_used}/{disk_total}/{disk_percent}%]\nTOMADA: {battery_plug}\n")                        
                         
                        cpu_text.value = f"{cpu}%"
                        ram_text.value = f"{ram}%"
                        battery_text.value = f"{battery}%"
                        disk_usage_text.value = f"{float(disk_used):.2f} GB"
                        disk_total_text.value = f"{float(disk_total):.2f} GB"
                        disk_percent_text.value = f"{disk_percent}"
                        battery_plug_text.value = f"{battery_plug}"

                        disk_progress_bar.value = float(disk_percent) / 100 
                        disk_progress_bar.update()
                                              
  
                        output_text.value = f"{data}\n"
                        output_text.update()
                        cpu_text.update()
                        ram_text.update()
                        battery_text.update()
                        disk_usage_text.update()
                        disk_total_text.update()
                        disk_percent_text.update()
                        battery_plug_text.update()
                        

                except (OSError, UnicodeError, ValueError) as error:
                    if page.route == "/show_data":
                        output_text.value = f"Erro ao receber dados: {error}\n"
                        output_text.update()
                finally:
                    close_connection(client_socket, client_reader)
                    if active_view_socket is client_socket:
                        active_view_socket = None
            
            page.update()
            threading.Thread(
                target=receive_data,
                args=(client_socket, client_reader),
                daemon=True,
            ).start()
        page.update()
    
    def view_pop(view):
        go_back(view)

    page.on_route_change = route_change
    page.on_view_pop = view_pop
    page.go(page.route)


ft.app(target=main)