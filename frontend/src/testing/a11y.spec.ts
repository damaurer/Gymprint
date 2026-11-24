import { expectNoA11yViolations } from './a11y';

describe('expectNoA11yViolations', () => {
  it('fails for a button without a name', async () => {
    const container = document.createElement('div');
    container.innerHTML = '<button type="button"></button>';
    document.body.append(container);
    await expect(expectNoA11yViolations(container)).rejects.toThrow(/button-name/);
    container.remove();
  });
});
