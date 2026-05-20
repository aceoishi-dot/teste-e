from tcp_server import TCPServer


def main():

    server = TCPServer(
        host="0.0.0.0",
        port=5000
    )

    server.run()


if __name__ == "__main__":
    main()