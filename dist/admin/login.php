<?php
require_once __DIR__ . '/auth.php';

if (!admin_exists_php()) {
    header('Location: /admin/setup.php');
    exit;
}

if (!empty($_SESSION['jc_admin_logged_in'])) {
    header('Location: /admin/orders.php');
    exit;
}

$error = '';
$success = !empty($_GET['reset']) ? 'Password reset successfully. Please sign in.' : '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $email = strtolower(trim($_POST['email'] ?? ''));
    $password = $_POST['password'] ?? '';
    $record = get_admin_record();

    if (!$record || strtolower($record['email']) !== $email) {
        $error = 'Invalid email or password.';
    } elseif (!empty($record['locked_until']) && time() < intval($record['locked_until'])) {
        $error = 'Too many failed login attempts. Please wait 5 minutes and try again.';
    } elseif (password_verify($password, $record['password_hash'])) {
        $record['failed_attempts'] = 0;
        $record['locked_until'] = 0;
        save_admin_record($record);
        session_regenerate_id(true);
        $_SESSION['jc_admin_logged_in'] = true;
        $_SESSION['jc_admin_email'] = $record['email'];
        header('Location: /admin/orders.php');
        exit;
    } else {
        $record['failed_attempts'] = intval($record['failed_attempts'] ?? 0) + 1;
        if ($record['failed_attempts'] >= 5) {
            $record['locked_until'] = time() + 300;
            $error = 'Too many failed login attempts. Locked for 5 minutes.';
        } else {
            $error = 'Invalid email or password.';
        }
        save_admin_record($record);
    }
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>Private Owner Login | Jumma Couture by Noman</title>
  <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Montserrat:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font-family: 'Montserrat', sans-serif; background: #0E0D0D; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px; }
    .auth-card { background: #FAF8F5; border: 1px solid #CBB279; border-radius: 10px; max-width: 420px; width: 100%; padding: 34px 30px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); }
    .brand-title { font-family: 'Cinzel', serif; font-size: 22px; color: #0E0D0D; margin: 0 0 6px 0; text-align: center; }
    .brand-sub { font-size: 11.5px; color: #8C7338; text-transform: uppercase; letter-spacing: 1.5px; font-weight: 700; text-align: center; margin-bottom: 22px; }
    .alert-error { background: #FEE2E2; border: 1px solid #FCA5A5; color: #991B1B; padding: 10px 14px; border-radius: 6px; font-size: 12.5px; margin-bottom: 16px; }
    .alert-success { background: #DCFCE7; border: 1px solid #86EFAC; color: #166534; padding: 10px 14px; border-radius: 6px; font-size: 12.5px; margin-bottom: 16px; }
    .form-group { margin-bottom: 16px; }
    .form-group label { display: block; font-size: 12px; font-weight: 600; color: #2A2621; margin-bottom: 6px; }
    .form-control { width: 100%; padding: 11px 14px; border: 1.5px solid #DDD6CA; border-radius: 6px; font-size: 13.5px; background: #FFF; }
    .btn-submit { width: 100%; padding: 13px; background: #0E0D0D; color: #FAF8F5; border: none; border-radius: 6px; font-size: 13px; font-weight: 700; letter-spacing: 1px; cursor: pointer; text-transform: uppercase; }
    .btn-submit:hover { background: #BFA15F; color: #0E0D0D; }
    .auth-links { display: flex; justify-content: space-between; margin-top: 18px; font-size: 12px; }
    .auth-links a { color: #6E6860; text-decoration: none; }
    .auth-links a:hover { color: #0E0D0D; text-decoration: underline; }
  </style>
</head>
<body>
  <div class="auth-card">
    <h1 class="brand-title">Owner Admin Login</h1>
    <div class="brand-sub">Jumma Couture by Noman</div>
    <?php if ($error): ?><div class="alert-error"><?= htmlspecialchars($error) ?></div><?php endif; ?>
    <?php if ($success): ?><div class="alert-success"><?= htmlspecialchars($success) ?></div><?php endif; ?>
    <form method="POST">
      <div class="form-group"><label>Owner Email</label><input type="email" name="email" class="form-control" required placeholder="Enter your admin email" /></div>
      <div class="form-group"><label>Password</label><input type="password" name="password" class="form-control" required placeholder="Enter your password" /></div>
      <button type="submit" class="btn-submit">Sign In to Dashboard</button>
    </form>
    <div class="auth-links">
      <a href="/admin/reset.php">Forgot Password?</a>
      <a href="/">← Back to Store</a>
    </div>
  </div>
</body>
</html>

