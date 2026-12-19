// Synthetic Responses service, only started by the isolated VM test.
package main

import (
	"encoding/json"
	"net/http"
	"regexp"
	"time"
)

func main() {
	label := regexp.MustCompile("^fixture-[a-z]+$")
	http.HandleFunc("/v1/responses", func(w http.ResponseWriter, r *http.Request) {
		var data struct{ Model string }
		if r.Method != "POST" || json.NewDecoder(http.MaxBytesReader(w, r.Body, 1000000)).Decode(&data) != nil || !label.MatchString(data.Model) {
			w.WriteHeader(400)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{
			"id": "resp_local", "object": "response", "created_at": 1, "model": data.Model, "status": "completed",
			"output": []any{map[string]any{"id": "msg_local", "type": "message", "role": "assistant", "status": "completed",
				"content": []any{map[string]any{"type": "output_text", "text": "answer-" + data.Model, "annotations": []any{}}}}},
			"usage": map[string]int{"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
		})
	})
	server := http.Server{Addr: "11.77.88.99:9090", ReadTimeout: 5 * time.Second, WriteTimeout: 5 * time.Second}
	server.ListenAndServe()
}
