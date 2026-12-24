"use strict";

// The sandboxed Windows execution host can reject libuv's account lookup with
// ENOMEM even when the process has a valid USERNAME.  GAOT's development
// runner uses a dependency which calls os.userInfo() only to choose a
// temporary directory.  Keep this narrow process-local fallback so a local
// loopback instance can start; production environments must not use it.
const os = require("node:os");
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
