import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    host: '127.0.0.1',
    port: 3000,
    strictPort: true,
    watch: {
      usePolling: true,
      interval: 300,
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 3000,
    strictPort: true,
  },
  build: {
    // Disable sourcemaps in production for smaller bundle
    sourcemap: false,
    // Enable minification
    minify: 'esbuild',
    // CSS code splitting
    cssCodeSplit: true,
    // Rollup options for manual chunk splitting
    rollupOptions: {
      output: {
        // Manual chunk configuration for better caching
        manualChunks: {
          // Vendor chunks - stable dependencies that rarely change
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          'vendor-ui': ['lucide-react', 'clsx', 'tailwind-merge'],
          // Feature chunks - group related functionality by entry point
          'features-auth': [
            './src/lib/auth.tsx',
            './src/lib/toast.tsx',
          ],
          'features-api': [
            './src/lib/apiClient.ts',
          ],
          'features-notifications': [
            './src/lib/notifications.tsx',
          ],
          'features-market': [
            './src/services/api.ts',
            './src/lib/marketInsights.ts',
          ],
          'features-quality': [
            './src/app/QualitySessionContext.tsx',
          ],
          'features-dashboard': [
            './src/services/dashboard.ts',
          ],
          'features-procurement': [
            './src/services/enquiriesApi.ts',
            './src/services/negotiationsApi.ts',
            './src/services/settlementApi.ts',
            './src/components/procurement/OffersPanel.tsx',
          ],
          'features-industry': [
            './src/services/industriesApi.ts',
            './src/lib/industries.ts',
          ],
          'features-b2c': [
            './src/services/b2cApi.ts',
            './src/lib/b2c.ts',
          ],
          'features-postharvest': [
            './src/lib/uploadLimits.ts',
          ],
        },
        // Chunk file naming for better cache invalidation
        chunkFileNames: 'assets/[name]-[hash].js',
        entryFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash].[ext]',
      },
    },
    // Increase chunk size warning limit (default 500kb)
    chunkSizeWarningLimit: 1000,
    // Target modern browsers for smaller output
    target: 'es2020',
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.ts',
    // Increase test timeout for slow integration tests
    testTimeout: 10000,
    // Run tests sequentially to avoid global fetch mock interference
    pool: 'threads',
    poolOptions: {
      threads: {
        singleThread: true,
      },
    },
    // Disable concurrency entirely
    sequence: {
      concurrent: false,
    },
  },
});