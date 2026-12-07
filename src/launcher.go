// Windows portable launcher. Build with GOOS=windows GOARCH=amd64 go build.
package main

import (
    "os"
    "os/exec"
    "path/filepath"
    "syscall"
    "unsafe"
)

func fail() {
    message, _ := syscall.UTF16PtrFromString("Không mở được TangScope. Hãy giải nén toàn bộ ZIP rồi xem tệp tangscope-error.log trong thư mục tạm.")
    title, _ := syscall.UTF16PtrFromString("TangScope")
    syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(message)), uintptr(unsafe.Pointer(title)), 16)
    os.Exit(1)
}

func main() {
    name, err := os.Executable()
    if err != nil { fail() }
    root := filepath.Dir(name)
    command := exec.Command(filepath.Join(root,"runtime","pythonw.exe"), filepath.Join(root,"source","app.py"))
    command.Dir = root
    log, err := os.CreateTemp(os.TempDir(),"tangscope-*.log")
    if err == nil {
        command.Stderr = log
        command.Stdout = log
        defer log.Close()
    }
    if err := command.Run(); err != nil {
        if log != nil {
            log.Close()
            os.Rename(log.Name(),filepath.Join(os.TempDir(),"tangscope-error.log"))
        }
        fail()
    }
    if log != nil { log.Close(); os.Remove(log.Name()) }
}
