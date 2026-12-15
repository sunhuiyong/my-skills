utils = {
  update_web_csrf: function (pm, csrfPath, csrfCookieName, csrfName) {
    // 获取当前请求的 URL - 先替换环境变量
    const request = pm.request;

    // 将 URL 转换为字符串并替换所有环境变量
    let urlString = request.url.toString();
    urlString = pm.variables.replaceIn(urlString);

    console.log("Original URL:", request.url.toString());
    console.log("Resolved URL:", urlString);

    // 从解析后的 URL 中提取协议和主机
    let protocol = "https";
    let host = "";

    try {
      // 尝试从字符串中解析 URL
      const urlMatch = urlString.match(/^(https?):\/\/([^\/]+)/);
      if (urlMatch) {
        protocol = urlMatch[1];
        host = urlMatch[2];
      } else {
        // 如果无法从完整 URL 解析，尝试使用 Postman 的 URL 对象
        protocol = request.url.protocol || "https";
        const hostArray = request.url.host;
        if (hostArray && Array.isArray(hostArray)) {
          // 替换每个 host 部分的环境变量
          host = hostArray
            .map((part) => pm.variables.replaceIn(part))
            .join(".");
        }
      }
    } catch (e) {
      console.error("URL parsing error:", e);
      // Fallback to Postman's URL object
      protocol = request.url.protocol || "https";
      const hostArray = request.url.host;
      if (hostArray && Array.isArray(hostArray)) {
        host = hostArray.map((part) => pm.variables.replaceIn(part)).join(".");
      }
    }

    if (!host) {
      console.error("无法获取请求的 host");
      console.error("URL string:", urlString);
      console.error("Request URL object:", request.url);
      throw new Error("Cannot determine request host");
    }

    // 构建 CSRF Cookie 获取接口的完整 URL
    const csrfUrl = `${protocol}://${host}${csrfPath}`;

    console.log(`Fetching CSRF token from: ${csrfUrl}`);

    // 发送请求获取 CSRF Cookie
    pm.sendRequest(
      {
        url: csrfUrl,
        method: "GET",
        header: {
          Accept: "*/*",
        },
      },
      function (err, response) {
        if (err) {
          console.error("获取 CSRF Cookie 失败:", err);
          throw new Error("Failed to fetch CSRF token: " + err);
        }

        console.log("CSRF API Response status:", response.status);

        // 从响应头中获取 Set-Cookie
        const setCookieHeader = response.headers.get("Set-Cookie");

        if (!setCookieHeader) {
          console.error("未找到 Set-Cookie 响应头");
          console.error("Available headers:", response.headers);
          throw new Error("Set-Cookie header not found in response");
        }

        console.log("获取到 Set-Cookie:", setCookieHeader);

        // 解析 Cookie（可能是字符串或数组）
        let cookies = Array.isArray(setCookieHeader)
          ? setCookieHeader
          : [setCookieHeader];
        let csrfToken = null;

        // 查找指定的 CSRF Cookie
        cookies.forEach((cookieString) => {
          // 解析 cookie 字符串，提取 name 和 value
          const cookieStr = cookieString.split(";")[0];
          const equalIndex = cookieStr.indexOf("=");
          const cookieName = equalIndex > 0 ? cookieStr.substring(0, equalIndex).trim() : cookieStr.trim();
          const cookieValue = equalIndex > 0 ? cookieStr.substring(equalIndex + 1).trim() : "";

          console.log(`解析到 Cookie: ${cookieName}=${cookieValue}`);

          // 保存到 Postman 环境变量
          pm.environment.set(cookieName, cookieValue);

          // 如果是我们要找的 CSRF Cookie，记录下来
          if (cookieName === csrfCookieName) {
            csrfToken = cookieValue;
            console.log(`找到 CSRF token: ${csrfToken}`);
          }
        });

        if (!csrfToken) {
          console.error(`未找到名为 '${csrfCookieName}' 的 Cookie`);
          throw new Error(
            `CSRF cookie '${csrfCookieName}' not found in response`,
          );
        }

        // 将 CSRF token 添加到当前请求中
        addCsrfToRequest(csrfToken);
      },
    );

    function addCsrfToRequest(token) {
      if (pm.request.body && pm.request.body.mode === "urlencoded") {
        pm.request.body.urlencoded.add({
          key: csrfName,
          value: token,
        });
        console.log(`CSRF token added to urlencoded body as '${csrfName}'`);
      } else if (pm.request.body && pm.request.body.mode === "formdata") {
        pm.request.body.formdata.add({
          key: csrfName,
          value: token,
        });
        console.log(`CSRF token added to formdata body as '${csrfName}'`);
      }

      // 也可以选择保存到环境变量供后续使用
      pm.environment.set("csrf_token", token);
      console.log("CSRF token processing completed");
    }
  },
};
