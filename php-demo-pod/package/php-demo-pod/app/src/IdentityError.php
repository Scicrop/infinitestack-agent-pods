<?php
declare(strict_types=1);

namespace DemoPod;

/** The request carries no valid X-IS-Identity. */
final class IdentityError extends \RuntimeException
{
}
