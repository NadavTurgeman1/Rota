import { Capacitor } from "@capacitor/core";
import { Directory, Encoding, Filesystem } from "@capacitor/filesystem";
import { Share } from "@capacitor/share";
import { downloadBlob } from "../components/week-png";
import { isNativeApp } from "../native/chrome";

/** Saves an .ics file. The installed app opens the system share sheet so Calendar can take it. */
export function saveCalendarFile(fileName: string, ics: string): void {
  const name = fileName.toLowerCase().endsWith(".ics") ? fileName : `${fileName}.ics`;
  if (isNativeApp() && shareCalendarFile(name, ics)) return;
  downloadBlob(new Blob([ics], { type: "text/calendar;charset=utf-8" }), name);
}

function shareCalendarFile(name: string, ics: string): boolean {
  const file = new File([ics], "rota-week.ics", { type: "text/calendar" });
  if (typeof navigator.share === "function" && navigator.canShare?.({ files: [file] })) {
    void navigator.share({ files: [file], title: name }).catch((error: unknown) => {
      if (error instanceof DOMException && error.name === "AbortError") return;
      void shareWithCapacitor(ics, name);
    });
    return true;
  }
  void shareWithCapacitor(ics, name);
  return true;
}

async function shareWithCapacitor(ics: string, title: string): Promise<void> {
  if (!Capacitor.isPluginAvailable("Filesystem") || !Capacitor.isPluginAvailable("Share")) {
    downloadBlob(new Blob([ics], { type: "text/calendar;charset=utf-8" }), "rota-week.ics");
    return;
  }
  try {
    const written = await Filesystem.writeFile({
      path: "rota-week.ics",
      data: ics,
      directory: Directory.Cache,
      encoding: Encoding.UTF8,
    });
    await Share.share({ title, url: written.uri, dialogTitle: title });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") return;
    downloadBlob(new Blob([ics], { type: "text/calendar;charset=utf-8" }), "rota-week.ics");
  }
}
