package main

import (
	"encoding/json"
	"github.com/sagernet/sing-box/experimental/libbox"
	"io"
	"os"
)

func main() {
	b, e := io.ReadAll(io.LimitReader(os.Stdin, 1048577))
	if e != nil || len(b) > 1048576 {
		os.Exit(2)
	}
	if json.NewEncoder(os.Stdout).Encode(libbox.CheckConfigDetailed(string(b))) != nil {
		os.Exit(3)
	}
}
