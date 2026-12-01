<?php
declare(strict_types=1);

namespace DemoPod;

/** Text the person reads, in their language. Code, logs and keys stay in English. */
final class Messages
{
    private const DEFAULT = 'en';

    private const MESSAGES = [
        'en' => [
            'title' => 'PHP Agent Pod',
            'subtitle' => 'Agent Pod example: PHP',
            'animation_alt' => 'Abstract animation',
            'who_am_i' => 'Who am I',
            'unauthorized' => 'Your session is not valid. Open the app again from the InfiniteStack.',
            'not_found' => 'This page does not exist.',
            'unexpected' => 'Something went wrong. If it keeps happening, contact your administrator.',
        ],
        'pt' => [
            'title' => 'Agent Pod em PHP',
            'subtitle' => 'Exemplo de Agent Pod: PHP',
            'animation_alt' => 'Animação abstrata',
            'who_am_i' => 'Quem sou eu',
            'unauthorized' => 'Sua sessão não é válida. Abra o app de novo pelo InfiniteStack.',
            'not_found' => 'Esta página não existe.',
            'unexpected' => 'Algo deu errado. Se continuar, fale com o administrador.',
        ],
    ];

    /** The first language of Accept-Language there are messages for ("pt-BR" becomes "pt"). */
    public static function language(): string
    {
        foreach (explode(',', $_SERVER['HTTP_ACCEPT_LANGUAGE'] ?? '') as $part) {
            $code = strtolower(explode('-', trim(explode(';', $part)[0]))[0]);
            if (isset(self::MESSAGES[$code])) {
                return $code;
            }
        }
        return self::DEFAULT;
    }

    public static function get(string $key): string
    {
        return self::MESSAGES[self::language()][$key];
    }
}
