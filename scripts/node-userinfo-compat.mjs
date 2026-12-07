// Windows-only development preload. The sandbox can reject libuv's account
// lookup even though the process has a valid USERNAME. `tsx` imports node:os
// through ESM, so the CommonJS preload cannot affect that import path.
import os from "node:os";

const originalUserInfo = os.userInfo;

os.userInfo = function userInfoCompat(options) {
  try {
    return originalUserInfo.call(os, options);
  } catch (error) {
    if (error && error.code === "ERR_SYSTEM_ERROR" && error.info?.syscall === "uv_os_get_passwd") {
      return {
        username: process.env.USERNAME || "local-gaot",
        uid: -1,
        gid: -1,
        shell: null,
        homedir: process.env.USERPROFILE || process.cwd(),
      };
    }
    throw error;
  }
};
