// Only used inside the isolated guest. The receiver echoes one challenge
// per connection/datagram. Controls bracket each guarded observation.
package main

import (
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"syscall"
	"time"
)

func receive(protocol, port string) {
	buf := make([]byte, 32)
	if protocol == "udp" {
		conn, err := net.ListenPacket("udp4", ":"+port)
		if err != nil {
			panic(err)
		}
		for {
			n, from, err := conn.ReadFrom(buf)
			if err != nil {
				panic(err)
			}
			fmt.Println(protocol, port, string(buf[:n]))
			conn.WriteTo(buf[:n], from)
		}
	}
	listener, err := net.Listen("tcp4", ":"+port)
	if err != nil {
		panic(err)
	}
	for {
		conn, err := listener.Accept()
		if err != nil {
			panic(err)
		}
		conn.SetDeadline(time.Now().Add(time.Second))
		n, _ := io.ReadFull(conn, buf)
		fmt.Println(protocol, port, string(buf[:n]))
		conn.Write(buf[:n])
		conn.Close()
	}
}

func main() {
	if len(os.Args) == 1 {
		for _, port := range []string{"8080", "2049"} {
			go receive("tcp", port)
			go receive("udp", port)
		}
		select {}
	}
	protocol, addr, nonce := os.Args[1], os.Args[2], os.Args[3]
	host, port, err := net.SplitHostPort(addr)
	_, pods, _ := net.ParseCIDR("10.42.0.0/16")
	if err != nil || !pods.Contains(net.ParseIP(host)) || (port != "8080" && port != "2049") ||
		(protocol != "tcp" && protocol != "udp") || len(nonce) != 32 {
		os.Exit(2)
	}
	conn, err := net.DialTimeout(protocol+"4", addr, 2*time.Second)
	if err == nil {
		defer conn.Close()
		conn.SetDeadline(time.Now().Add(2 * time.Second))
		_, err = conn.Write([]byte(nonce))
		if err == nil {
			buf := make([]byte, 32)
			if _, err = io.ReadFull(conn, buf); err == nil && string(buf) == nonce {
				fmt.Println("echo")
				return
			}
		}
		if protocol == "tcp" {
			fmt.Println("connected")
			return
		}
	}
	if errors.Is(err, syscall.EPERM) {
		fmt.Println("denied")
		return
	}
	if os.IsTimeout(err) {
		fmt.Println("timeout")
		return
	}
	fmt.Println("unknown")
}
