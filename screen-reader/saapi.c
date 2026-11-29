/*
 * SAAPI64.dll - a stand-in "System Access" TTS driver for Tolk.
 *
 * WHAT THIS IS
 * ------------
 * Diablo 4 talks to screen readers through a library called Tolk. Tolk
 * supports several real screen readers by name, one of which is "System
 * Access" (Serotek/HumanWare). Tolk finds System Access purely by trying
 * to LoadLibrary a DLL named SAAPI64.dll (SAAPI32.dll on 32-bit) sitting
 * next to the game exe / on PATH, and then GetProcAddress'ing four plain
 * exported functions from it:
 *
 *     bool __stdcall SA_IsRunning(void);
 *     bool __stdcall SA_SayW(const wchar_t *str);
 *     bool __stdcall SA_BrlShowTextW(const wchar_t *str);
 *     bool __stdcall SA_StopAudio(void);
 *
 * (Confirmed straight from Tolk's own source, ScreenReaderDriverSA.cpp/.h,
 * https://github.com/dkager/tolk.)
 *
 * If SA_IsRunning() returns true, Tolk treats System Access as "the active
 * screen reader" and routes every bit of speech/braille text the game
 * exposes for accessibility through SA_SayW / SA_BrlShowTextW instead. It
 * never actually talks to the real System Access product.
 *
 * This file implements exactly that interface. Instead of speaking or
 * brailling anything, it just records what it was handed - same data the
 * game already exposes to any real screen reader, nothing read from game
 * memory, no injection, no automation, no input simulation.
 *
 * OUTPUT
 * ------
 * Right now everything gets appended to a log file:
 *   %USERPROFILE%\Documents\D4ME\tts_log.txt
 *
 * File writes use raw Win32 CreateFileW/WriteFile rather than CRT stdio
 * (_wfopen etc). An earlier version used _wfopen(path, L"a, ccs=UTF-8"),
 * which relies on a CRT text-mode feature that the legacy system
 * msvcrt.dll (what MinGW links against by default) does not implement -
 * fopen silently returned NULL there and nothing ever got written, even
 * though SA_SayW/SA_IsRunning still returned TRUE to the caller. Talking
 * straight to Win32 avoids depending on which CRT happens to be present.
 *
 * ForwardText() below is the single choke point for "what happens to a
 * line of text" - swap/extend its body later to also push over a named
 * pipe or local socket to a companion app, without touching anything else.
 */

#include <windows.h>
#include <wchar.h>

static CRITICAL_SECTION g_lock;
static BOOL g_lockInit = FALSE;

/* ---- logging ------------------------------------------------------- */

static void EnsureLockInit(void) {
    if (!g_lockInit) {
        InitializeCriticalSection(&g_lock);
        g_lockInit = TRUE;
    }
}

/* Builds %USERPROFILE%\Documents\D4ME\tts_log.txt into outPath.
 * outPathCount is the size of outPath in wchar_t elements. */
static BOOL BuildLogPath(wchar_t *outPath, size_t outPathCount) {
    wchar_t profile[MAX_PATH];
    DWORD n = GetEnvironmentVariableW(L"USERPROFILE", profile, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return FALSE;

    wchar_t docs[MAX_PATH];
    if (_snwprintf(docs, MAX_PATH - 1, L"%s\\Documents", profile) < 0) return FALSE;
    docs[MAX_PATH - 1] = L'\0';

    wchar_t dir[MAX_PATH];
    if (_snwprintf(dir, MAX_PATH - 1, L"%s\\D4ME", docs) < 0) return FALSE;
    dir[MAX_PATH - 1] = L'\0';

    /* Best-effort; ignore "already exists" (both calls are harmless no-ops
     * if the folders are already there). */
    CreateDirectoryW(docs, NULL);
    CreateDirectoryW(dir, NULL);

    if (_snwprintf(outPath, (int)outPathCount - 1, L"%s\\tts_log.txt", dir) < 0) return FALSE;
    outPath[outPathCount - 1] = L'\0';
    return TRUE;
}

/* Appends `line` (already-formatted, NUL-terminated) to the file at `path`
 * as UTF-8, writing a BOM once if the file is being created for the first
 * time. Uses raw Win32 calls only - no CRT stdio involved. */
static void AppendUtf8Line(const wchar_t *path, const wchar_t *line) {
    HANDLE h = CreateFileW(path, FILE_APPEND_DATA,
                            FILE_SHARE_READ | FILE_SHARE_WRITE,
                            NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) return;

    /* OPEN_ALWAYS sets last-error to ERROR_ALREADY_EXISTS if the file was
     * already there; capture that before any other call can clobber it. */
    DWORD openResult = GetLastError();

    if (openResult != ERROR_ALREADY_EXISTS) {
        static const unsigned char bom[3] = { 0xEF, 0xBB, 0xBF };
        DWORD written = 0;
        WriteFile(h, bom, sizeof(bom), &written, NULL);
    }

    int utf8Len = WideCharToMultiByte(CP_UTF8, 0, line, -1, NULL, 0, NULL, NULL);
    if (utf8Len > 0) {
        char *buf = (char *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)utf8Len);
        if (buf) {
            int converted = WideCharToMultiByte(CP_UTF8, 0, line, -1, buf, utf8Len, NULL, NULL);
            if (converted > 0) {
                DWORD written = 0;
                /* converted includes the NUL terminator; drop it from the write. */
                WriteFile(h, buf, (DWORD)(converted - 1), &written, NULL);
            }
            HeapFree(GetProcessHeap(), 0, buf);
        }
    }

    CloseHandle(h);
}

/* Single choke point for what happens to captured text. Currently: log it.
 * Extend this later to also forward over a named pipe / socket. */
static void ForwardText(const wchar_t *channel, const wchar_t *str) {
    EnsureLockInit();
    EnterCriticalSection(&g_lock);

    wchar_t path[MAX_PATH];
    if (BuildLogPath(path, MAX_PATH)) {
        wchar_t line[8192];
        SYSTEMTIME st;
        GetLocalTime(&st);
        /* _snwprintf doesn't guarantee NUL-termination on truncation, so
         * force it explicitly; the line is then safe to use either way. */
        _snwprintf(line, 8191,
                   L"[%04d-%02d-%02d %02d:%02d:%02d.%03d] [%s] %s\r\n",
                   st.wYear, st.wMonth, st.wDay,
                   st.wHour, st.wMinute, st.wSecond, st.wMilliseconds,
                   channel, str ? str : L"");
        line[8191] = L'\0';
        AppendUtf8Line(path, line);
    }

    /* TODO: forward to a companion app here too, e.g.:
     *   HANDLE pipe = CreateFileW(L"\\\\.\\pipe\\D4ME_TTS", GENERIC_WRITE, 0,
     *                              NULL, OPEN_EXISTING, 0, NULL);
     *   if (pipe != INVALID_HANDLE_VALUE) {
     *       DWORD written;
     *       WriteFile(pipe, str, (DWORD)(wcslen(str) * sizeof(wchar_t)), &written, NULL);
     *       CloseHandle(pipe);
     *   }
     */

    LeaveCriticalSection(&g_lock);
}

/* ---- the four exports Tolk requires ---------------------------------- */

__declspec(dllexport) BOOL __stdcall SA_IsRunning(void) {
    /* Tell Tolk "System Access is active" so it selects this driver. */
    return TRUE;
}

__declspec(dllexport) BOOL __stdcall SA_SayW(const wchar_t *str) {
    ForwardText(L"speech", str);
    return TRUE;
}

__declspec(dllexport) BOOL __stdcall SA_BrlShowTextW(const wchar_t *str) {
    ForwardText(L"braille", str);
    return TRUE;
}

__declspec(dllexport) BOOL __stdcall SA_StopAudio(void) {
    /* Nothing is actually being spoken, so there's nothing to stop. */
    return TRUE;
}

/* ---- standard DLL entry point ---------------------------------------- */

BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD reason, LPVOID reserved) {
    (void)hinstDLL;
    (void)reserved;
    switch (reason) {
        case DLL_PROCESS_ATTACH:
            EnsureLockInit();
            break;
        case DLL_PROCESS_DETACH:
            if (g_lockInit) DeleteCriticalSection(&g_lock);
            break;
    }
    return TRUE;
}
