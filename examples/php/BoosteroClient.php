<?php
/**
 * Boostero API v2 client, PHP 7.4+ with the curl extension.
 * Covers all ten calls: services, add, status (single and batch), refill (single and
 * batch), refill_status (single and batch), cancel and balance.
 * Full reference: https://boostero.com/api
 * Set the key in the environment: BOOSTERO_API_KEY=...
 */

class BoosteroException extends Exception {}

class BoosteroClient
{
    const API_URL = 'https://boostero.com/api/v2';
    const BATCH_LIMIT = 100;

    private $apiKey;

    public function __construct($apiKey = null)
    {
        $this->apiKey = $apiKey ?: getenv('BOOSTERO_API_KEY');
        if (!$this->apiKey) {
            throw new InvalidArgumentException('Set BOOSTERO_API_KEY or pass $apiKey');
        }
    }

    private function call($action, array $params = [])
    {
        $params['key'] = $this->apiKey;
        $params['action'] = $action;

        $ch = curl_init(self::API_URL);
        curl_setopt_array($ch, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => http_build_query($params),
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_TIMEOUT => 30,
            CURLOPT_SSL_VERIFYPEER => true,
            CURLOPT_SSL_VERIFYHOST => 2,
        ]);
        $body = curl_exec($ch);
        $http = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $err = curl_error($ch);
        curl_close($ch);

        if ($body === false) {
            throw new BoosteroException("Request failed: $err");
        }
        // 401 and 404 carry the error in the body too, so read the body first.
        $data = json_decode($body, true);
        if (!is_array($data)) {
            throw new BoosteroException("Non-JSON response, HTTP $http");
        }
        if (isset($data['error'])) {
            throw new BoosteroException($data['error'] . " (HTTP $http)");
        }
        return $data;
    }

    private static function ids(array $ids)
    {
        if (count($ids) < 1 || count($ids) > self::BATCH_LIMIT) {
            throw new InvalidArgumentException('Send between 1 and ' . self::BATCH_LIMIT . ' IDs per call');
        }
        return implode(',', $ids);
    }

    public function services() { return $this->call('services'); }
    public function balance() { return $this->call('balance'); }

    /** Default order type; pass ['runs' => .., 'interval' => ..] in $extra for drip-feed. */
    public function add($service, $link, $quantity = null, array $extra = [])
    {
        $params = array_merge(['service' => $service, 'link' => $link], $extra);
        if ($quantity !== null) {
            $params['quantity'] = $quantity;
        }
        return $this->call('add', $params)['order'];
    }

    public function status($order) { return $this->call('status', ['order' => $order]); }
    public function statuses(array $orders) { return $this->call('status', ['orders' => self::ids($orders)]); }
    public function cancel(array $orders) { return $this->call('cancel', ['orders' => self::ids($orders)]); }

    public function refill($order) { return $this->call('refill', ['order' => $order])['refill']; }
    public function refills(array $orders) { return $this->call('refill', ['orders' => self::ids($orders)]); }
    public function refillStatus($refill) { return $this->call('refill_status', ['refill' => $refill]); }
    public function refillStatuses(array $refills) { return $this->call('refill_status', ['refills' => self::ids($refills)]); }
}

// Example run: php BoosteroClient.php
if (PHP_SAPI === 'cli' && realpath($argv[0]) === __FILE__) {
    $client = new BoosteroClient();
    $services = $client->services();
    echo 'Services in catalogue: ' . count($services) . PHP_EOL;
    print_r($client->balance());
}
