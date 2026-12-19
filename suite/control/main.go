// Standalone HEAD receiver, bound only to a synthetic address inside the VM.
package main

import (
	"crypto/tls"
	"net/http"
	"os"
	"time"
)

func main() {
	file, err := os.OpenFile("/run/heads", os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if err != nil {
		os.Exit(1)
	}
	defer file.Close()
	server := http.Server{
		Addr:              "11.0.0.7:443",
		TLSConfig:         &tls.Config{MinVersion: tls.VersionTLS12},
		ReadHeaderTimeout: 5 * time.Second,
		Handler: http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != "HEAD" || r.Host != "control.suite.test" || r.TLS.ServerName != r.Host || r.URL.Path != "/" {
				http.Error(w, "invalid", 400)
				return
			}
			if _, err := file.WriteString("H"); err != nil {
				os.Exit(1)
			}
			w.WriteHeader(204)
		}),
	}
	if server.ListenAndServeTLS("/run/control.crt", "/run/control.key") != nil {
		os.Exit(1)
	}
}
