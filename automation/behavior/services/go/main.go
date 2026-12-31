package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"github.com/gin-contrib/cors"
	"github.com/gin-contrib/gzip"
	"github.com/gin-contrib/sessions"
	"github.com/gin-contrib/sessions/cookie"
	"github.com/gin-gonic/gin"
	"html/template"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"time"
)

const sample = "Cedar"

type Item struct {
	Name string `json:"name" xml:"name" yaml:"name"`
}

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func send(w http.ResponseWriter, v string) { fmt.Fprint(w, v) }
func checkBasic(user, pass string) bool    { return user == "leaf" && pass == "demo" }
func std() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /param/{name}", func(w http.ResponseWriter, r *http.Request) { send(w, r.PathValue("name")) })
	m.HandleFunc("POST /method", func(w http.ResponseWriter, r *http.Request) { send(w, "posted") })
	m.HandleFunc("GET /query", func(w http.ResponseWriter, r *http.Request) { send(w, r.URL.Query().Get("name")) })
	m.HandleFunc("POST /form", func(w http.ResponseWriter, r *http.Request) { send(w, r.PostFormValue("name")) })
	m.HandleFunc("POST /multi", func(w http.ResponseWriter, r *http.Request) {
		f, _, e := r.FormFile("sample")
		must(e)
		defer f.Close()
		io.Copy(w, f)
	})
	m.Handle("GET /files/", http.StripPrefix("/files/", http.FileServer(http.Dir("files"))))
	m.HandleFunc("GET /redirect", func(w http.ResponseWriter, r *http.Request) { http.Redirect(w, r, "/dest", 302) })
	m.HandleFunc("GET /set", func(w http.ResponseWriter, r *http.Request) {
		http.SetCookie(w, &http.Cookie{Name: "plant", Value: sample, Path: "/"})
	})
	m.HandleFunc("GET /cookie", func(w http.ResponseWriter, r *http.Request) { c, e := r.Cookie("plant"); must(e); send(w, c.Value) })
	m.HandleFunc("GET /status", func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(202) })
	m.HandleFunc("POST /raw", func(w http.ResponseWriter, r *http.Request) { io.Copy(w, r.Body) })
	m.HandleFunc("GET /input", func(w http.ResponseWriter, r *http.Request) { send(w, r.Header.Get("X-Plant")) })
	m.HandleFunc("GET /output", func(w http.ResponseWriter, r *http.Request) { w.Header().Set("X-Tree", sample) })
	m.HandleFunc("POST /limit", func(w http.ResponseWriter, r *http.Request) {
		_, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 4))
		if err != nil {
			w.WriteHeader(413)
			return
		}
		send(w, "OK")
	})
	m.Handle("/timeout", http.TimeoutHandler(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { <-r.Context().Done() }), 15*time.Millisecond, "late"))
	m.HandleFunc("/bytes", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("ETag", `"cedar"`)
		http.ServeContent(w, r, "tree.txt", time.Time{}, strings.NewReader("0123456789"))
	})
	m.HandleFunc("/auth", func(w http.ResponseWriter, r *http.Request) {
		u, p, ok := r.BasicAuth()
		if !ok || !checkBasic(u, p) {
			w.WriteHeader(401)
			return
		}
		send(w, u)
	})
	m.HandleFunc("/stream", func(w http.ResponseWriter, r *http.Request) {
		send(w, "pine")
		w.(http.Flusher).Flush()
		send(w, "tree")
	})
	m.HandleFunc("/detect", func(w http.ResponseWriter, r *http.Request) {
		send(w, http.DetectContentType([]byte("<html><body>Hello</body></html>")))
	})
	m.HandleFunc("GET /head", func(w http.ResponseWriter, r *http.Request) { w.Header().Set("X-Head", "yes"); send(w, "body") })
	m.Handle("/csrf", http.NewCrossOriginProtection().Handler(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { send(w, "OK") })))
	return m
}
func ginApp(log *bytes.Buffer) http.Handler {
	gin.SetMode(gin.ReleaseMode)
	app := gin.New()
	app.HandleMethodNotAllowed = true
	must(app.SetTrustedProxies([]string{"127.0.0.1"}))
	app.Use(gin.LoggerWithWriter(log), gin.RecoveryWithWriter(io.Discard), cors.New(cors.Config{AllowOrigins: []string{"https://site.example"}, AllowMethods: []string{"GET", "POST"}}))
	app.Use(func(c *gin.Context) { c.Set("plant", sample); c.Next() })
	app.SetHTMLTemplate(template.Must(template.New("garden").Parse("<b>{{.}}</b>")))
	app.Group("/group").GET("/leaf", func(c *gin.Context) { c.String(200, "green") })
	app.GET("/param/:name", func(c *gin.Context) { c.String(200, c.Param("name")) })
	app.GET("/query", func(c *gin.Context) { c.String(200, c.Query("name")) })
	app.POST("/method", func(c *gin.Context) { c.String(200, "posted") })
	app.GET("/middleware", func(c *gin.Context) { c.String(200, c.GetString("plant")) })
	for _, format := range []string{"json", "xml", "yaml"} {
		app.POST("/"+format, func(c *gin.Context) {
			var i Item
			var err error
			switch format {
			case "json":
				err = c.ShouldBindJSON(&i)
			case "xml":
				err = c.ShouldBindXML(&i)
			case "yaml":
				err = c.ShouldBindYAML(&i)
			}
			if err != nil {
				c.Status(400)
				return
			}
			c.String(200, i.Name)
		})
	}
	app.POST("/form", func(c *gin.Context) { c.String(200, c.PostForm("name")) })
	app.POST("/multi", func(c *gin.Context) {
		f, e := c.FormFile("sample")
		must(e)
		r, e := f.Open()
		must(e)
		defer r.Close()
		io.Copy(c.Writer, r)
	})
	app.POST("/raw", func(c *gin.Context) { b, e := c.GetRawData(); must(e); c.Data(200, "text/plain", b) })
	app.GET("/object", func(c *gin.Context) { c.JSON(200, Item{sample}) })
	app.GET("/html", func(c *gin.Context) { c.HTML(200, "garden", sample) })
	app.GET("/redirect", func(c *gin.Context) { c.Redirect(302, "/dest") })
	app.Static("/files", "files")
	app.GET("/download", func(c *gin.Context) { c.FileAttachment("files/tree.txt", "tree.txt") })
	app.GET("/status", func(c *gin.Context) { c.Status(202) })
	app.HEAD("/head", func(c *gin.Context) { c.Header("X-Head", "yes"); c.Status(200) })
	app.GET("/input", func(c *gin.Context) { c.String(200, c.GetHeader("X-Plant")) })
	app.GET("/output", func(c *gin.Context) { c.Header("X-Tree", sample) })
	app.GET("/set", func(c *gin.Context) { c.SetCookie("plant", sample, 300, "/", "", false, true) })
	app.GET("/cookie", func(c *gin.Context) { s, e := c.Cookie("plant"); must(e); c.String(200, s) })
	app.GET("/stream", func(c *gin.Context) {
		i := 0
		c.Stream(func(w io.Writer) bool {
			i++
			if i == 1 {
				fmt.Fprint(w, "pine")
				return true
			}
			fmt.Fprint(w, "tree")
			return false
		})
	})
	app.GET("/events", func(c *gin.Context) { c.SSEvent("plant", sample) })
	app.NoRoute(func(c *gin.Context) { c.String(404, "lost") })
	app.NoMethod(func(c *gin.Context) { c.String(405, "method") })
	app.GET("/auth", gin.BasicAuth(gin.Accounts{"leaf": "demo"}), func(c *gin.Context) { c.String(200, c.GetString(gin.AuthUserKey)) })
	app.GET("/proxy", func(c *gin.Context) { c.String(200, c.ClientIP()) })
	app.GET("/panic", func(c *gin.Context) { panic("test") })
	app.GET("/compress", gzip.Gzip(gzip.DefaultCompression), func(c *gin.Context) { c.String(200, strings.Repeat("tree", 512)) })
	app.GET("/session", sessions.Sessions("indexsession", cookie.NewStore([]byte("temporary-cookie-fixture-key-12345"))), func(c *gin.Context) {
		s := sessions.Default(c)
		if v := s.Get("plant"); v != nil {
			c.String(200, v.(string))
			return
		}
		s.Set("plant", sample)
		must(s.Save())
		c.String(200, "saved")
	})
	return app
}
func main() {
	if len(os.Args) > 3 && os.Args[2] == "--tls" {
		gin.SetMode(gin.ReleaseMode)
		a := gin.New()
		a.GET("/tls", func(c *gin.Context) { c.String(200, "Cedar") })
		must(a.RunTLS("127.0.0.1:"+os.Args[3], "cert.pem", "key.pem"))
		return
	}

	var host http.Handler
	var log bytes.Buffer
	ginMode := os.Args[1] == "gin"
	if ginMode {
		host = ginApp(&log)
	} else {
		host = std()
	}
	var extras [][]string
	add := func(k, s, e, a string) { extras = append(extras, []string{k, s, e, a}) }
	rec := httptest.NewRecorder()
	host.ServeHTTP(rec, httptest.NewRequest("GET", "/param/Pine", nil))
	add("HTTP request testing", "Dispatch an in-memory GET through the router and capture its response.", "200 Pine", fmt.Sprint(rec.Code, " ", rec.Body.String()))
	if ginMode {
		add("Logging", "Capture the path written by Gin’s request logger for an in-memory request.", "true", fmt.Sprint(strings.Contains(log.String(), "/param/Pine")))
	} else {
		srv := httptest.NewUnstartedServer(host)
		srv.EnableHTTP2 = true
		srv.StartTLS()
		client := srv.Client()
		client.Timeout = 3 * time.Second
		r, err := client.Get(srv.URL + "/param/Maple")
		must(err)
		b, err := io.ReadAll(r.Body)
		must(err)
		r.Body.Close()
		add("TLS server", "Start an httptest TLS server and verify a request reaches the registered handler over TLS.", "true Maple", fmt.Sprint(r.TLS != nil, " ", string(b)))
		add("HTTP client", "Use the server’s configured HTTP client to read its local resource.", "200 Maple", fmt.Sprint(r.StatusCode, " ", string(b)))
		add("HTTP/2", "Negotiate a local HTTP/2 connection through a TLS-enabled httptest server.", "HTTP/2.0", r.Proto)
		err = srv.Config.Shutdown(context.Background())
		_, closed := client.Get(srv.URL + "/param/Maple")
		srv.Close()
		add("Graceful shutdown", "Shut down an idle server and verify new connections are refused.", "true", fmt.Sprint(err == nil && closed != nil))
	}
	l, err := net.Listen("tcp4", "127.0.0.1:0")
	must(err)
	json.NewEncoder(os.Stdout).Encode(map[string]any{"port": l.Addr().(*net.TCPAddr).Port, "extras": extras})
	must(http.Serve(l, host))
}
