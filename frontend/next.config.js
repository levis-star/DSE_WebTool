/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // The native SWC binary crashes (SIGBUS) in this sandbox, so we fall back to
  // the Babel pipeline (.babelrc) and Terser-based minification instead.
  swcMinify: false,
};

module.exports = nextConfig;
