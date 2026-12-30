package main

import (
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"os"
	"strconv"

	"github.com/gin-gonic/gin"
)

type record struct {
	ID    int    `json:"id"`
	Label string `json:"label"`
	Group int    `json:"group"`
}

func respond(w http.ResponseWriter, key string) {
	id, err := strconv.Atoi(key)
	var body []byte
	code := http.StatusOK
	if err != nil || id < 0 || id >= 1000 {
		code = http.StatusBadRequest
		body, err = json.Marshal(map[string]string{"error": "Invalid record"})
	} else {
		body, err = json.Marshal(record{id, "Record " + strconv.Itoa(id), id % 7})
	}
	if err != nil {
		panic(err)
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	w.Write(body)
}

func main() {
	var app http.Handler
	switch os.Args[1] {
	case "gin":
		gin.SetMode(gin.ReleaseMode)
		g := gin.New()
		g.GET("/records/:key", func(c *gin.Context) { respond(c.Writer, c.Param("key")) })
		app = g
	case "go-net-http":
		mux := http.NewServeMux()
		mux.HandleFunc("GET /records/{key}", func(w http.ResponseWriter, r *http.Request) {
			respond(w, r.PathValue("key"))
		})
		app = mux
	default:
		panic("Unknown server")
	}
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		panic(err)
	}
	fmt.Println(listener.Addr().(*net.TCPAddr).Port)
	panic(http.Serve(listener, app))
}
