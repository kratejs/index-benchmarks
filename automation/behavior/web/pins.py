"""Reviewed direct dependencies. The first package identifies each profile."""
react = 'react@19.3.1 react-dom@19.3.1'
vite = 'vite@8.4.6 @vitejs/plugin-react@6.4.0'
angular = ' '.join(f'@angular/{name}@22.3.4' for name in 'core common compiler compiler-cli forms platform-browser router'.split())
pins = {
    'remix': 'remix@3.5.0',
    'react-router': f'react-router@8.5.5 {react}',
    'qwik-city': '@builder.io/qwik-city@1.20.5 @builder.io/qwik@1.20.5 vite@7.3.8',
    'fresh': 'deno@2.9.10',
    'krate': '@krate/core@0.6.0 @krate/runtime@0.6.0 preact@10.29.8',
    'vite-react': f'{vite} {react} playwright@1.66.1',
    'angular': f'{angular} rxjs@7.8.2 tslib@2.8.1 typescript@6.0.3 @angular/build@22.3.2 @angular/cli@22.3.2',
    'next-js': f'next@16.5.3 {react}',
    'astro': 'astro@7.5.5 @astrojs/node@11.2.3',
    'sveltekit': '@sveltejs/kit@3.7.0 @sveltejs/adapter-node@6.0.8 @sveltejs/adapter-static@4.0.2 @sveltejs/vite-plugin-svelte@7.4.0 svelte@5.63.0 vite@8.4.6',
    # Pin the tested serializer. The registry no longer serves the 1.8.11 archive.
    'solidstart': '@solidjs/start@2.2.6 solid-js@1.9.15 @solidjs/router@1.0.3 vite@8.4.6 h3@2.0.1-rc.26 seroval@1.9.12',
    'tanstack-start': f'@tanstack/react-start@1.170.3 @tanstack/react-router@1.172.1 {react} {vite} seroval@1.9.12',
    'nuxt': 'nuxt@4.7.1 vue@3.5.48 vue-router@5.7.7 seroval@1.9.12',
    'gatsby': 'gatsby@5.16.3 react@18.3.1 react-dom@18.3.1 ajv@8.17.1',
}
