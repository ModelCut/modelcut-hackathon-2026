// craco.config.js
const path = require("path");
require("dotenv").config();
const { devServerOverrides } = require("./devServerProxy");

// webpack-dev-server v5 options from the CRA v4-style configuration.
function makeDevServerV5Compatible(devServerConfig) {
  const {
    https,
    onAfterSetupMiddleware,
    onBeforeSetupMiddleware,
    onListening,
    setupMiddlewares,
    ...compatibleConfig
  } = devServerConfig;

  compatibleConfig.server =
    typeof https === "object"
      ? { type: "https", options: https }
      : https
        ? "https"
        : "http";
  compatibleConfig.headers = {
    ...compatibleConfig.headers,
    "Cross-Origin-Resource-Policy": "same-origin",
  };

  if (onBeforeSetupMiddleware || setupMiddlewares) {
    compatibleConfig.setupMiddlewares = (middlewares, devServer) => {
      if (onBeforeSetupMiddleware) {
        onBeforeSetupMiddleware(devServer);
      }

      return setupMiddlewares
        ? setupMiddlewares(middlewares, devServer)
        : middlewares;
    };
  }

  compatibleConfig.onListening = (devServer) => {
    devServer.close ??= (callback) => devServer.stopCallback(callback);

    if (onListening) {
      onListening(devServer);
    }
    if (onAfterSetupMiddleware) {
      onAfterSetupMiddleware(devServer);
    }
  };

  return compatibleConfig;
}

const webpackConfig = {
  eslint: {
    configure: {
      extends: ["plugin:react-hooks/recommended"],
      rules: {
        "react-hooks/rules-of-hooks": "error",
        "react-hooks/exhaustive-deps": "warn",
      },
    },
  },
  webpack: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
    configure: (config) => {
      // Fewer watched directories in development.
      config.watchOptions = {
        ...config.watchOptions,
        ignored: ["**/node_modules/**", "**/.git/**", "**/build/**", "**/dist/**", "**/coverage/**", "**/public/**"],
      };
      return config;
    },
  },
};

const configureDevServer = (devServerConfig) => {
  // Same-origin `/api` in development (forwarded to the local backend) and accepted host names.
  const overrides = devServerOverrides(process.env, devServerConfig);
  overrides.warnings.forEach((w) => console.warn(`[dev-proxy] ${w}`));
  devServerConfig.proxy = overrides.proxy;
  devServerConfig.allowedHosts = overrides.allowedHosts;
  devServerConfig.host = overrides.host;
  return devServerConfig;
};

webpackConfig.devServer = (devServerConfig) => makeDevServerV5Compatible(configureDevServer(devServerConfig));

module.exports = webpackConfig;
