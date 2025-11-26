import mysql.connector
from mysql.connector import Error
from decimal import Decimal

# --- KONFIGURASI DATABASE ---
DB_CONFIG = {
    'host': 'localhost',
    'database': 'uts_ecomerce',
    'user': 'root',
    'password': 'pass123'
}

# --- FUNGSI KONEKSI ---
def create_connection():
    """Membuat koneksi ke database MySQL."""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            print("Koneksi ke database berhasil.")
            return connection
        else:
            print("Koneksi gagal. Cek konfigurasi.")
            return None
    except Error as e:
        print("\n" + "="*50)
        print("!!! KONEKSI GAGAL !!!")
        print(f"Pastikan MySQL Server Anda berjalan dan database '{DB_CONFIG['database']}' tersedia.")
        print(f"Detail Error: {e}")
        print("="*50)
        return None

# --- FUNGSI 1: CEK SALDO ---
def get_user_balance(connection, user_id):
    """Mengambil saldo saat ini dari tabel Account."""
    cursor = connection.cursor()
    query = "SELECT balance FROM Account WHERE user_id = %s"
    try:
        cursor.execute(query, (user_id,))
        result = cursor.fetchone()
        if result:
            return Decimal(result[0])
        print(f"Peringatan: User ID {user_id} tidak memiliki akun di tabel Account.")
        return Decimal(0.00)
    except Error as e:
        print(f"Error mengambil saldo: {e}")
        return None
    finally:
        cursor.close()

# --- FUNGSI 2: TOP UP ---
def perform_topup(connection, user_id, amount):
    """Memanggil SP_TopUp_Saldo untuk menambah saldo user."""
    cursor = connection.cursor()
    try:
        connection.rollback()
        cursor.callproc("SP_TopUp_Saldo", [user_id, amount])
        
        for result in cursor.stored_results():
            print(f"\n--- HASIL DARI SP_TopUp_Saldo ---")
            for row in result.fetchall():
                print(f"Pesan Database: {row[0]}")
        
        connection.commit()
        return True

    except Error as e:
        print(f"\n--- GAGAL TOP UP ---")
        print(f"Error database (SP Top Up): {e}")
        connection.rollback()
        return False
    finally:
        cursor.close()

# --- FUNGSI 3: CHECKOUT ---
def perform_checkout(connection, user_id):
    """Memanggil SP_Checkout_Pesanan (untuk membuat order, bayar, dan menghapus keranjang)."""
    cursor = connection.cursor()
    try:
        connection.rollback()
        cursor.callproc("SP_Checkout_Pesanan", [user_id])
        
        for result in cursor.stored_results():
            print(f"\n--- HASIL DARI SP_Checkout_Pesanan ---")
            for row in result.fetchall():
                print(f"Pesan Database: {row[0]}")
        
        connection.commit()
        return True

    except Error as e:
        print(f"\n--- GAGAL CHECKOUT ---")
        print(f"Error database (SP Checkout): {e}")
        connection.rollback()
        return False
    finally:
        cursor.close()

# --- FUNGSI 4: DAFTAR PRODUK ---
def list_available_products(connection):
    """Mengambil dan menampilkan daftar produk yang tersedia."""
    cursor = connection.cursor()
    query = "SELECT product_id, name, price, stock FROM Product WHERE stock > 0 ORDER BY product_id"
    try:
        cursor.execute(query)
        products = cursor.fetchall()

        if not products:
            print("\n!!! Tidak ada produk yang tersedia saat ini !!!")
            return []

        print("\n" + "=="*35)
        print(f"{'ID':<5}{'NAMA PRODUK':<35}{'HARGA':<20}{'STOK':<10}")
        print("=="*35)
        
        product_ids = []
        for prod in products:
            product_id, name, price, stock = prod
            product_ids.append(product_id)
            print(f"{product_id:<5}{name:<35}Rp {price:,.2f}{'':<17}{stock:<10}")
        print("=="*35)
        
        return product_ids
    except Error as e:
        print(f"Error saat mengambil daftar produk: {e}")
        return []
    finally:
        cursor.close()

# --- FUNGSI 5: TAMBAH KE KERANJANG ---
def add_to_cart(connection, user_id):
    """Memasukkan produk ke Cart_Item user."""
    valid_product_ids = list_available_products(connection)
    if not valid_product_ids:
        return

    try:
        product_id = int(input("Masukkan ID Produk yang ingin dibeli: "))
        qty = int(input("Masukkan Jumlah (Qty): "))
    except ValueError:
        print("Input ID Produk atau Jumlah tidak valid (harus angka).")
        return
    
    if qty <= 0:
        print("Jumlah harus lebih dari nol.")
        return
    
    if product_id not in valid_product_ids:
        print(f"\n❌ GAGAL: ID Produk {product_id} tidak ditemukan atau tidak tersedia.")
        return

    cursor = connection.cursor()
    
    insert_update_query = """
    INSERT INTO Cart_Item (user_id, product_id, qty)
    VALUES (%s, %s, %s)
    ON DUPLICATE KEY UPDATE qty = qty + VALUES(qty);
    """
    
    try:
        connection.rollback()
        cursor.execute(insert_update_query, (user_id, product_id, qty))
        connection.commit()
        print(f"\n✅ Berhasil menambahkan {qty} item (ID {product_id}) ke keranjang User {user_id}.")
        print("   Catatan: Jika stok tidak cukup, database akan membatalkan operasi ini.")
        
    except Error as e:
        if e.errno == 1452:
            print(f"\n❌ GAGAL: User ID {user_id} belum terdaftar di tabel yang relevan (misalnya tabel User atau Account).")
            print("   Mohon ganti User ID (menu 7) atau pastikan User ID tersebut ada di database.")
        elif e.errno == 1644:
            print(f"\n❌ GAGAL (Stok/Trigger): {e.msg}") 
        else:
             print(f"\n❌ GAGAL MENAMBAH KE KERANJANG. Error Database (Error Code {e.errno}): {e.msg}")
        
        connection.rollback()
    finally:
        cursor.close()

# --- FUNGSI 6: LIHAT KERANJANG ---
def view_cart(connection, user_id):
    """Menampilkan isi keranjang (Cart_Item) user saat ini."""
    cursor = connection.cursor()
    query = """
    SELECT 
        p.name AS product_name, 
        ci.qty, 
        p.price,
        (ci.qty * p.price) AS subtotal
    FROM 
        Cart_Item ci
    JOIN 
        Product p ON ci.product_id = p.product_id
    WHERE 
        ci.user_id = %s;
    """
    try:
        cursor.execute(query, (user_id,))
        items = cursor.fetchall()

        print("\n" + "=="*35)
        print(f"ISI KERANJANG BELANJA USER ID {user_id}")
        print("=="*35)

        if not items:
            print("Keranjang kosong.")
            return

        total_belanja = Decimal(0)
        
        print(f"{'No.':<4}{'Nama Produk':<35}{'Qty':<6}{'Harga Satuan':<15}{'Subtotal':<15}")
        print("-" * 75)
        
        for i, item in enumerate(items):
            product_name, qty, price, subtotal = item
            price_str = f"Rp {price:,.2f}"
            subtotal_str = f"Rp {subtotal:,.2f}"
            print(f"{i+1:<4}{product_name:<35}{qty:<6}{price_str:<15}{subtotal_str:<15}")
            total_belanja += subtotal
        
        print("-" * 75)
        print(f"{'TOTAL BELANJA':<60} {total_belanja:,.2f} IDR")
        print("=="*35)

    except Error as e:
        print(f"Error saat melihat keranjang: {e}")
    finally:
        cursor.close()

# --- FUNGSI 7: LIHAT ORDER HEADER ---
def view_order_header(connection, user_id):
    """Menampilkan riwayat Order Header (ringkasan pesanan) user."""
    cursor = connection.cursor()
    # Menganalisis error: 'total_amount' kemungkinan adalah 'Total_Amount'
    query = """
    SELECT 
        order_id, 
        order_date, 
        total, 
        status
    FROM 
        Order_Header
    WHERE 
        user_id = %s
    ORDER BY order_date DESC;
    """
    try:
        cursor.execute(query, (user_id,))
        orders = cursor.fetchall()

        print("\n" + "==" * 45)
        print(f"DAFTAR ORDER HEADER USER ID {user_id}")
        print("==" * 45)

        if not orders:
            print("Tidak ada riwayat Order Header.")
            return

        print(f"{'ID Order':<10}{'Tanggal Order':<25}{'Total Bayar':<20}{'Status Bayar':<15}")
        print("-" * 90)

        for order in orders:
            order_id, order_date, total_amount, payment_status = order
            total_amount_str = f"Rp {total_amount:,.2f}"
            print(f"{order_id:<10}{str(order_date):<25}{total_amount_str:<20}{payment_status:<15}")
        
        print("==" * 45)
    except Error as e:
        print(f"Error saat melihat order header: {e}")
    finally:
        cursor.close()

# --- FUNGSI 8: LIHAT ORDER DETAIL ---
def view_order_detail(connection, user_id):
    """Menampilkan detail item dalam Order tertentu berdasarkan ID Order."""
    order_id_input = input("Masukkan ID Order yang ingin dilihat detailnya: ")
    try:
        order_id = int(order_id_input)
    except ValueError:
        print("Input ID Order tidak valid.")
        return

    cursor = connection.cursor()
    # Menganalisis error: 'od.price' kemungkinan adalah 'Price' (mengikuti skema Order_Detail)
    query = """
    SELECT 
        oh.order_id, 
        p.name, 
        od.qty, 
        od.Price_at_order, 
        (od.qty * od.Price_at_order) AS subtotal
    FROM 
        Order_Detail od
    JOIN 
        Order_Header oh ON od.order_id = oh.order_id
    JOIN 
        Product p ON od.product_id = p.product_id
    WHERE 
        oh.order_id = %s AND oh.user_id = %s;
    """
    try:
        cursor.execute(query, (order_id, user_id))
        details = cursor.fetchall()

        print("\n" + "==" * 45)
        print(f"DETAIL PESANAN ORDER ID {order_id} (User ID {user_id})")
        print("==" * 45)

        if not details:
            print(f"Order ID {order_id} tidak ditemukan atau bukan milik User ID {user_id}.")
            return

        total_belanja = Decimal(0)

        print(f"{'No.':<4}{'Nama Produk':<35}{'Qty':<6}{'Harga Satuan':<15}{'Subtotal':<15}")
        print("-" * 75)

        for i, item in enumerate(details):
            # item[3] adalah od.Price (harga satuan saat order)
            _, product_name, qty, price, subtotal = item 
            price_str = f"Rp {price:,.2f}"
            subtotal_str = f"Rp {subtotal:,.2f}"
            print(f"{i+1:<4}{product_name:<35}{qty:<6}{price_str:<15}{subtotal_str:<15}")
            total_belanja += subtotal

        print("-" * 75)
        print(f"{'TOTAL ORDER':<60} {total_belanja:,.2f} IDR")
        print("==" * 45)
        
    except Error as e:
        print(f"Error saat melihat order detail: {e}")
    finally:
        cursor.close()


def display_menu(user_id):
    # Pilihan menu diperbarui
    print("\n" + "="*50)
    print(f"SISTEM E-COMMERCE CLI (User ID Aktif: {user_id})")
    print("="*50)
    print("1. Cek Saldo Saat Ini")
    print("2. Top Up Saldo")
    print("3. Proses Checkout Pesanan (dan Pembayaran)")
    print("4. Tambah Produk ke Keranjang")
    print("5. Lihat Keranjang Saya")
    print("6. Lihat Daftar Order Header")
    print("7. Lihat Detail Order")
    print("8. Ganti User ID")
    print("9. Keluar")
    print("-" * 50)
    
    while True:
        choice = input("Masukkan Pilihan Anda (1-9): ")
        if choice in ['1', '2', '3', '4', '5', '6', '7', '8', '9']:
            return choice
        print("Pilihan tidak valid. Silakan masukkan angka 1 sampai 9.")

def main():
    conn = create_connection()
    if conn is None:
        return

    try:
        user_id_input = input("Masukkan User ID (Default: 2 - Andi): ")
        user_id = int(user_id_input) if user_id_input else 2
    except ValueError:
        print("Input User ID tidak valid. Menggunakan User ID default (2).")
        user_id = 2

    while True:
        choice = display_menu(user_id)
        
        if choice == '1':
            saldo = get_user_balance(conn, user_id)
            if saldo is not None:
                print(f"\n>>> SALDO AKTUAL: Rp {saldo:,.2f}")
            
        elif choice == '2':
            try:
                amount = float(input("Masukkan Jumlah Top Up (contoh: 150000): "))
                if amount > 0:
                    perform_topup(conn, user_id, amount)
                else:
                    print("Jumlah harus positif.")
            except ValueError:
                print("Input jumlah tidak valid.")
                
        elif choice == '3':
            confirm = input(f"Yakin ingin memproses CHECKOUT untuk User ID {user_id}? (y/n): ")
            if confirm.lower() == 'y':
                perform_checkout(conn, user_id)
            else:
                print("Checkout dibatalkan.")
        
        elif choice == '4':
            add_to_cart(conn, user_id)
            
        elif choice == '5':
            view_cart(conn, user_id)

        elif choice == '6':
            view_order_header(conn, user_id)

        elif choice == '7':
            view_order_detail(conn, user_id)

        elif choice == '8':
            try:
                new_user_id = int(input("Masukkan User ID baru (misal: 3 - Budi): "))
                if new_user_id > 0:
                    user_id = new_user_id
                    print(f"\n--- User ID berhasil diganti menjadi: {user_id} ---")
                else:
                    print("User ID tidak valid.")
            except ValueError:
                print("Input tidak valid.")

        elif choice == '9':
            print("Terima kasih, program diakhiri.")
            break
        
    if conn and conn.is_connected():
        conn.close()
        print("Koneksi database ditutup.")

if __name__ == "__main__":
    main()