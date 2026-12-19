import React, { lazy, Suspense } from 'react';

const JarvisOrb = lazy(() =>
  import('jarvis-ai-web-animation').then(({ JarvisOrb }) => ({ default: JarvisOrb })),
);

const loginOrbPalette = {
  core: 0xfff9d1,
  primary: 0xf4d21f,
  secondary: 0xd6ac00,
  tertiary: 0xffe875,
  deep: 0x332a00,
  fallback: 'radial-gradient(circle at 50% 50%, #fff9d1 0%, #f4d21f 30%, #332a00 75%, transparent)',
};

export default function LoginOrb({ className, size }) {
  return (
    <div className={className} aria-hidden="true">
      <Suspense fallback={null}>
        <JarvisOrb
          size={size}
          state="idle"
          palette={loginOrbPalette}
          quality="balanced"
          interactive={false}
          ariaLabel="Maatram welcome orb"
        />
      </Suspense>
    </div>
  );
}
