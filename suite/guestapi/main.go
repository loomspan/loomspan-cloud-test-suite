// Guest-only HTTP transport. Neither bearer tokens nor mint output leave the VM.
package main

import (
	"bytes"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"strings"
	"time"
)

func main() {
	if len(os.Args) != 3 {
		os.Exit(1)
	}
	ip, user := os.Args[1], os.Args[2]
	if !strings.HasPrefix(ip, "10.43.") || net.ParseIP(ip).To4() == nil {
		os.Exit(1)
	}
	transport := &http.Transport{}
	client := &http.Client{Transport: transport, Timeout: 10 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	if user == "jwks" {
		ca, err := os.ReadFile("/run/issuer.pem")
		pool := x509.NewCertPool()
		const host = "test-issuer.default.svc.cluster.local"
		if err != nil || !pool.AppendCertsFromPEM(ca) {
			os.Exit(1)
		}
		transport.TLSClientConfig = &tls.Config{RootCAs: pool, ServerName: host}
		req, err := http.NewRequest("GET", "https://"+ip+":8443/auth/v1/.well-known/jwks.json", nil)
		if err != nil {
			os.Exit(1)
		}
		req.Host = host + ":8443"
		resp, err := client.Do(req)
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
		defer resp.Body.Close()
		var doc struct {
			Keys []struct{ Kty, Crv, X, Y string }
		}
		if json.NewDecoder(resp.Body).Decode(&doc) != nil || len(doc.Keys) != 1 {
			os.Exit(1)
		}
		k := doc.Keys[0]
		if k.Kty != "EC" || k.Crv != "P-256" || k.X == "" || k.Y == "" {
			os.Exit(1)
		}
		fmt.Printf("%x", sha256.Sum256([]byte(k.X+"."+k.Y)))
		return
	}
	var in struct {
		Method, Path string
		Body         json.RawMessage
		Archive      []byte
	}
	decoder := json.NewDecoder(os.Stdin)
	decoder.DisallowUnknownFields()
	if decoder.Decode(&in) != nil || decoder.Decode(new(any)) != io.EOF || !strings.HasPrefix(in.Path, "/api/cloud/v1/") {
		os.Exit(1)
	}
	contentType := "application/json"
	if in.Archive != nil {
		if in.Body != nil || in.Method != "POST" || !strings.HasPrefix(in.Path, "/api/cloud/v1/applications/") || !strings.HasSuffix(in.Path, "/staging") || len(in.Archive) == 0 || len(in.Archive) > 1000000 {
			os.Exit(1)
		}
		contentType = "application/zip"
		in.Body = in.Archive
	}
	endpoint := "http://" + ip + ":8080"
	const ingress = "cloud.loomspan.localhost"
	if strings.HasPrefix(user, "ingress-") {
		user = strings.TrimPrefix(user, "ingress-")
		ca, err := os.ReadFile("/run/ingress.pem")
		pool := x509.NewCertPool()
		if err != nil || !pool.AppendCertsFromPEM(ca) {
			os.Exit(1)
		}
		transport.TLSClientConfig = &tls.Config{RootCAs: pool, ServerName: ingress, MinVersion: tls.VersionTLS12}
		endpoint = "https://" + ip
	}
	req, err := http.NewRequest(in.Method, endpoint+in.Path, bytes.NewReader(in.Body))
	if err != nil {
		os.Exit(1)
	}
	if transport.TLSClientConfig != nil {
		req.Host = ingress
	}
	req.Header.Set("Content-Type", contentType)
	switch user {
	case "missing":
	case "invalid":
		req.Header.Set("Authorization", "Bearer invalid")
	case "owner", "nonowner":
		token, err := exec.Command("kubectl", "--request-timeout=10s", "exec", "test-issuer", "--", "/fixture/tool", "mint", "-dir", "/fixture/state", "-user", user).Output()
		if err != nil {
			os.Exit(1)
		}
		req.Header.Set("Authorization", "Bearer "+strings.TrimSpace(string(token)))
	default:
		os.Exit(1)
	}
	resp, err := client.Do(req)
	if err != nil {
		os.Exit(1)
	}
	defer resp.Body.Close()
	fmt.Println(resp.StatusCode)
	if _, err := io.Copy(os.Stdout, resp.Body); err != nil {
		os.Exit(1)
	}
}
