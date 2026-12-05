import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';

import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { provideTestTranslations } from '../../../testing/translations';
import { fakeVoice } from '../../../testing/voice';
import { DeviceSettingsService } from '../settings/device-settings.service';
import { DictationService } from './dictation.service';

describe('DictationService (#114)', () => {
  const context = { language: 'de' as const, terms: ['Kniebeuge'] };

  function setup(options: Parameters<typeof fakeVoice>[0] = {}, confirm = true) {
    localStorage.removeItem('gp.device');
    const voice = fakeVoice(options);
    const confirms = { confirm: vi.fn(async () => confirm) };
    TestBed.configureTestingModule({
      providers: [
        provideTestTranslations(),
        ...voice.providers,
        { provide: ConfirmService, useValue: confirms },
      ],
    });
    TestBed.inject(TranslateService).use('de');
    const dictation = TestBed.inject(DictationService);
    const texts: string[] = [];
    dictation.textsFor('chat').subscribe((text) => texts.push(text));
    return { ...voice, confirms, dictation, texts, device: TestBed.inject(DeviceSettingsService) };
  }

  afterEach(() => {
    vi.useRealTimers();
    localStorage.removeItem('gp.device');
  });

  it('explains the microphone once, records, and hands over the text without keeping audio', async () => {
    const { dictation, recognition, confirms, texts, device } = setup();
    await dictation.start('chat', context);
    expect(confirms.confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Mikrofon verwenden?' }),
    );
    expect(device.micExplained()).toBe(true);
    expect(recognition.contexts).toEqual([{ language: 'de', exerciseNames: ['Kniebeuge'] }]);
    expect(dictation.view()).toBe('recording');
    expect(dictation.owner()).toBe('chat');

    dictation.stop();
    expect(dictation.view()).toBe('transcribing');
    recognition.say('Ich will Muskeln aufbauen');
    expect(texts).toEqual(['Ich will Muskeln aufbauen']);
    expect(dictation.view()).toBe('idle');
    expect(recognition.buffered).toBe(false);

    // Beim zweiten Mal keine Erklärung mehr
    await dictation.start('chat', context);
    expect(confirms.confirm).toHaveBeenCalledTimes(1);
  });

  it('stays idle when the explanation is declined', async () => {
    const { dictation, recognition } = setup({}, false);
    await dictation.start('chat', context);
    expect(recognition.contexts).toHaveLength(0);
    expect(dictation.view()).toBe('idle');
  });

  it('offers the download instead of recording without a model', async () => {
    const { dictation, recognition, confirms, packages } = setup({ installed: false });
    expect(dictation.view()).toBe('missing');
    await dictation.start('chat', context);
    expect(confirms.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'Sprachmodell laden?',
        message: expect.stringContaining('40 MB'),
      }),
    );
    expect(packages.download).toHaveBeenCalled();
    expect(recognition.contexts).toHaveLength(0);
  });

  it('hides the microphone on slow devices and without a model on the server', () => {
    const slow = setup();
    slow.device.voiceTooSlow.set(true);
    expect(slow.dictation.view()).toBe('slow');
    TestBed.resetTestingModule();
    expect(setup({ installed: false, state: 'unavailable' }).dictation.view()).toBe('hidden');
  });

  it('stops by itself after 60 seconds', async () => {
    const { dictation, device } = setup();
    device.micExplained.set(true);
    vi.useFakeTimers();
    await dictation.start('chat', context);
    vi.advanceTimersByTime(59_000);
    expect(dictation.view()).toBe('recording');
    expect(dictation.elapsed()).toBe(59);
    vi.advanceTimersByTime(1_500);
    expect(dictation.view()).toBe('transcribing');
  });

  it('reports an empty result as nothing heard', async () => {
    const { dictation, recognition, texts, device } = setup();
    device.micExplained.set(true);
    await dictation.start('chat', context);
    dictation.stop();
    recognition.say('');
    expect(texts).toEqual(['']);
    expect(dictation.view()).toBe('idle');
  });

  it('keeps the error note after the microphone failed until the next recording', async () => {
    const { dictation, recognition, device } = setup();
    device.micExplained.set(true);
    await dictation.start('chat', context);
    recognition.mic.set('error');
    TestBed.tick();
    // Die Erkennung gibt das Mikrofon frei und meldet danach `off`
    recognition.mic.set('off');
    TestBed.tick();
    expect(dictation.view()).toBe('error');

    await dictation.start('chat', context);
    expect(dictation.view()).toBe('recording');
  });

  it('waits longer for the text of a long recording', async () => {
    const { dictation, recognition, texts, device } = setup();
    device.micExplained.set(true);
    vi.useFakeTimers();
    await dictation.start('chat', context);
    vi.advanceTimersByTime(50_000);
    dictation.stop();
    // Ein langsames, noch zugelassenes Gerät braucht für 50 s Ton deutlich über eine Minute
    vi.advanceTimersByTime(80_000);
    expect(dictation.view()).toBe('transcribing');
    recognition.say('Ich trainiere dreimal die Woche');
    expect(texts).toEqual(['Ich trainiere dreimal die Woche']);
  });
});
