// Query links are also used directly from disk. Keep browser navigation native.
export default {
  outDir: ".krate/rendered",
  spa: false,
  viewTransitions: false,
  minify: false,
  compress: { gzip: false, brotli: false },
};
