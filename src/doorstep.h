#pragma once
#include "home.h"
#include <dbghelp.h>
#include <iostream>
#include <string>

// What happens before the first frame and after the last one: one game at a time, trouble told in
// plain words, and a small file to look at when the game falls over.
namespace coast {
struct Trouble : std::runtime_error {
    enum Kind { Files, Card, Memory, Driver } kind;
    Trouble(Kind k, const std::string& what) : std::runtime_error(what), kind(k) {}
};
namespace doorstep {
inline constexpr wchar_t Name[] = L"MAESTRAL", Class[] = L"MaestralWindow";
inline bool turkish() { return PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_TURKISH; }
inline void tell(const wchar_t* tr, const wchar_t* en) {
    const std::wstring log = L"\n\n" + (home() / "maestral.log").wstring();
    MessageBoxW(nullptr, ((turkish() ? tr : en) + log).c_str(), Name, MB_ICONWARNING | MB_SETFOREGROUND);
}
inline void tell(const std::exception& e) {
    if (auto* t = dynamic_cast<const Trouble*>(&e)) switch (t->kind) {
        case Trouble::Files:
            return tell(L"Oyunun dosyaları eksik ya da bozuk. Oyunu yeniden kurun ya da paketi eksiksiz çıkarın.",
                        L"Some game files are missing or damaged. Reinstall the game or extract the whole package again.");
        case Trouble::Card:
            return tell(L"Ekran kartı bu oyunu çalıştıramıyor. DirectX 12 ya da Vulkan destekleyen bir kart ve güncel sürücü gerekiyor.",
                        L"This graphics card cannot run the game. It needs DirectX 12 or Vulkan and an up-to-date driver.");
        case Trouble::Memory:
            return tell(L"Bellek yetmedi. Açık programları kapatıp yeniden deneyin.", L"Not enough memory. Close other programs and try again.");
        case Trouble::Driver:
            return tell(L"Ekran kartı sürücüsü durdu. İlerlemeniz kayıtlı. Sürücüyü güncelleyip oyunu yeniden açın.",
                        L"The graphics driver stopped. Your progress is saved. Update the driver and start the game again.");
        }
    if (dynamic_cast<const std::bad_alloc*>(&e))
        return tell(L"Bellek yetmedi. Açık programları kapatıp yeniden deneyin.", L"Not enough memory. Close other programs and try again.");
    tell(L"Beklenmedik bir sorun çıktı ve oyun kapandı. İlerlemeniz kayıtlı.", L"Something unexpected happened and the game closed. Your progress is saved.");
}
inline bool quiet = false; // tests write the file but show nothing
inline LONG WINAPI fell(EXCEPTION_POINTERS* at) {
    static bool once = false;
    if (once) return EXCEPTION_CONTINUE_SEARCH;
    once = true;
    std::cerr << "Crash " << std::hex << at->ExceptionRecord->ExceptionCode << " at " << at->ExceptionRecord->ExceptionAddress << " base "
              << GetModuleHandle(nullptr) << std::dec << std::endl;
    // The way that led there, as offsets for build-release/Maestral.map.
    {
        CONTEXT c = *at->ContextRecord;
        const auto base = reinterpret_cast<DWORD64>(GetModuleHandleW(nullptr));
        std::cerr << "Way";
        for (int i = 0; i < 48 && c.Rip; ++i) {
            std::cerr << " " << c.Rip - base;
            DWORD64 image = 0;
            if (auto* f = RtlLookupFunctionEntry(c.Rip, &image, nullptr)) {
                void* data = nullptr;
                DWORD64 frame = 0;
                RtlVirtualUnwind(UNW_FLAG_NHANDLER, image, c.Rip, f, &c, &data, &frame, nullptr);
            } else c.Rip = *reinterpret_cast<DWORD64*>(c.Rsp), c.Rsp += 8;
        }
        std::cerr << std::endl;
    }
    const auto name = (quiet ? std::filesystem::path("tests") : home()) / "maestral.dmp";
    HANDLE file = CreateFileW(name.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file != INVALID_HANDLE_VALUE) {
        MINIDUMP_EXCEPTION_INFORMATION info{GetCurrentThreadId(), at, FALSE};
        MiniDumpWriteDump(GetCurrentProcess(), GetCurrentProcessId(), file, MiniDumpWithThreadInfo, &info, nullptr, nullptr);
        CloseHandle(file);
    }
    if (!quiet) tell(L"Beklenmedik bir sorun çıktı ve oyun kapandı. İlerlemeniz kayıtlı.", L"Something unexpected happened and the game closed. Your progress is saved.");
    return EXCEPTION_EXECUTE_HANDLER;
}
// False when the game is open already; its window comes to the front instead.
inline bool alone() {
    static HANDLE sign = CreateMutexW(nullptr, FALSE, L"Local\\MaestralGame");
    if (!sign || GetLastError() != ERROR_ALREADY_EXISTS) return true;
    if (HWND other = FindWindowW(Class, nullptr)) {
        if (IsIconic(other)) ShowWindow(other, SW_RESTORE);
        SetForegroundWindow(other);
    }
    return false;
}
} // namespace doorstep
} // namespace coast
