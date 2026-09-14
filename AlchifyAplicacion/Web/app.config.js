const staticConfig = require('./app.json');

const allAndroidArchitectures = ['armeabi-v7a', 'arm64-v8a', 'x86', 'x86_64'];
const configuredArchitectures = process.env.ALCHIFY_ANDROID_ABIS
  ?.split(',')
  .map((architecture) => architecture.trim())
  .filter(Boolean);

module.exports = () => ({
  ...staticConfig.expo,
  plugins: [
    ...staticConfig.expo.plugins,
    [
      'expo-build-properties',
      {
        android: {
          buildArchs:
            configuredArchitectures?.length > 0
              ? configuredArchitectures
              : allAndroidArchitectures,
          enableMinifyInReleaseBuilds: true,
          enableShrinkResourcesInReleaseBuilds: true,
          enableBundleCompression: true,
        },
      },
    ],
  ],
});
