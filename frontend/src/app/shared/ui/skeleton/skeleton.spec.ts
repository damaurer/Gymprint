import { render } from '@testing-library/angular';

import { Skeleton } from './skeleton';

describe('Skeleton', () => {
  it('is hidden from assistive technology and takes its shape', async () => {
    const { container } = await render(`<gp-skeleton shape="circle" width="40px" />`, {
      imports: [Skeleton],
    });
    const skeleton = container.querySelector('gp-skeleton') as HTMLElement;
    expect(skeleton.getAttribute('aria-hidden')).toBe('true');
    expect(skeleton.classList).toContain('circle');
    expect(skeleton.style.getPropertyValue('--gp-skeleton-width')).toBe('40px');
  });
});
